let inputQueue = [];
let currentInput = '';
let inputOffset = 0;
let outputBuffer = '';
let started = false;
let engineScriptUrl = '';

function hasPendingInput() {
  return inputOffset < currentInput.length || inputQueue.length > 0;
}

function readInputCharacter() {
  if (inputOffset >= currentInput.length) {
    currentInput = inputQueue.shift() ?? '';
    inputOffset = 0;
  }
  if (currentInput.length === 0) return null;
  return currentInput.charCodeAt(inputOffset++);
}

function enqueueCommand(line) {
  if (typeof line !== 'string' || /[\r\n]/.test(line)) {
    self.postMessage({ type: 'error', message: 'UCI commands must be single lines.' });
    return;
  }
  inputQueue.push(`${line}\n`);
}

function emitOutputCharacter(character) {
  if (character === null) {
    if (outputBuffer.length > 0) {
      self.postMessage({ type: 'uci', line: outputBuffer });
      outputBuffer = '';
    }
    return;
  }
  outputBuffer += String.fromCharCode(character);
  if (character === 10) {
    self.postMessage({ type: 'uci', line: outputBuffer.replace(/\n$/, '') });
    outputBuffer = '';
  }
}

function getMappedPersonalityFiles() {
  const contents = FS.readFile('/personalities/basic.ini', { encoding: 'utf8' });
  const files = new Set();
  for (const line of contents.split(/\r?\n/)) {
    if (!line.includes('=')) continue;
    const mapping = /^([A-Za-z0-9_-]+)=([A-Za-z0-9_.-]+\.txt)$/.exec(line);
    if (!mapping) throw new Error(`Unsupported personality mapping syntax: ${line}`);
    const filename = mapping[2];
    files.add(filename);
  }
  if (files.size === 0) throw new Error('No personality mappings found in basic.ini.');
  return [...files].sort();
}

function reportStage(stage, details = {}) {
  self.postMessage({ type: 'stage', stage, ...details });
}

function describeError(error) {
  if (error === null || typeof error !== 'object') return String(error);
  return ['name', 'message', 'code', 'errno', 'path', 'stack']
    .map((key) => error[key] === undefined ? null : `${key}=${error[key]}`)
    .filter(Boolean)
    .join(' ') || String(error);
}

function reportRodentRunFailure(error) {
  if (error?.name === 'ExitStatus' && error.status === 0) {
    reportStage('engine-exited-cleanly');
    self.postMessage({ type: 'finished' });
    return;
  }
  self.postMessage({
    type: 'error',
    message: `Rodent UCI loop failed: ${describeError(error)}`,
  });
}

function startRodentRun() {
  let runPromise;
  reportStage('rodent-ccall-starting');
  try {
    runPromise = Module.ccall('rodent_run', null, [], [], { async: true });
  } catch (error) {
    reportStage('rodent-ccall-threw', { detail: describeError(error) });
    reportRodentRunFailure(error);
    return;
  }

  reportStage('rodent-ccall-returned', {
    thenable: Boolean(runPromise && typeof runPromise.then === 'function'),
  });
  Promise.resolve(runPromise)
    .then(() => {
      reportStage('rodent-ccall-resolved');
      self.postMessage({ type: 'finished' });
    })
    .catch((error) => {
      reportStage('rodent-ccall-rejected', { detail: describeError(error) });
      reportRodentRunFailure(error);
    });
}

reportStage('worker-script-loaded');
let firstMessageReceived = false;

function startEngine(commands) {
  if (started) throw new Error('Rodent Worker can only be started once.');
  if (!Array.isArray(commands) || commands.some((line) => typeof line !== 'string')) {
    throw new Error('The run message must include a UCI command array.');
  }
  started = true;
  commands.forEach(enqueueCommand);
  engineScriptUrl = new URL('../rodent.js', self.location.href).href;
  reportStage('run-received', { commandCount: commands.length });

  self.Module = {
    locateFile: (path) => new URL(path, engineScriptUrl).href,
    uciInputAvailable: hasPendingInput,
    stdin: readInputCharacter,
    stdout: emitOutputCharacter,
    stderr: emitOutputCharacter,
    printErr: (text) => self.postMessage({ type: 'stderr', line: String(text) }),
    onAbort: (reason) => self.postMessage({ type: 'error', message: `Emscripten aborted: ${describeError(reason)}` }),
    onRuntimeInitialized: () => {
      try {
        const requiredFiles = [
          '/books/guide.bin',
          '/books/guide/active.bin',
          '/books/rodent.bin',
          '/personalities/basic.ini',
          '/personalities/default.txt',
          ...getMappedPersonalityFiles().map((filename) => `/personalities/${filename}`),
        ];
        const files = requiredFiles.map((path) => {
          let stat;
          try {
            stat = FS.stat(path);
          } catch (error) {
            throw new Error(`Could not stat preloaded Rodent asset ${path}: ${describeError(error)}`);
          }
          if (stat.size <= 0) throw new Error(`Missing or empty Rodent asset: ${path}`);
          return { path, size: stat.size };
        });
        self.postMessage({ type: 'data-ready', files });
        reportStage('runtime-assets-ready', { assetCount: files.length });
      } catch (error) {
        self.postMessage({
          type: 'error',
          message: `Preloaded MEMFS asset validation failed: ${describeError(error)}`,
        });
        throw error;
      }
      startRodentRun();
    },
  };
  reportStage('importing-engine', { url: engineScriptUrl });
  importScripts(engineScriptUrl);
  reportStage('engine-import-returned');
}

function handleWorkerMessage({ data }) {
  reportStage(
    firstMessageReceived ? 'worker-message-received' : 'first-message-received',
    { requestType: data?.type },
  );
  firstMessageReceived = true;
  try {
    if (data?.type === 'run') {
      startEngine(data.commands);
    } else if (data?.type === 'command' && started) {
      enqueueCommand(data.line);
    } else {
      throw new Error(`Unexpected Worker request: ${String(data?.type)}`);
    }
  } catch (error) {
    self.postMessage({ type: 'error', message: error instanceof Error ? error.message : String(error) });
  }
}

self.addEventListener('message', handleWorkerMessage);
