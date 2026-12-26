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
    const mapping = /^\s*([^=]+?)\s*=\s*([^;\s]+\.txt)\s*(?:;.*)?$/i.exec(line);
    if (!mapping) continue;
    const filename = mapping[2];
    if (filename.includes('/') || filename.includes('\\')) {
      throw new Error(`Invalid personality filename in basic.ini: ${filename}`);
    }
    files.add(filename);
  }
  if (files.size === 0) throw new Error('No personality mappings found in basic.ini.');
  return [...files].sort();
}

function startEngine(commands) {
  if (started) throw new Error('Rodent Worker can only be started once.');
  if (!Array.isArray(commands) || commands.some((line) => typeof line !== 'string')) {
    throw new Error('The run message must include a UCI command array.');
  }
  started = true;
  commands.forEach(enqueueCommand);
  engineScriptUrl = new URL('../rodent.js', self.location.href).href;

  self.Module = {
    locateFile: (path) => new URL(path, engineScriptUrl).href,
    uciInputAvailable: hasPendingInput,
    printErr: (text) => self.postMessage({ type: 'stderr', line: String(text) }),
    onAbort: (reason) => self.postMessage({ type: 'error', message: `Emscripten aborted: ${reason}` }),
    preRun: [() => {
      const requiredFiles = [
        '/books/guide.bin',
        '/books/guide/active.bin',
        '/books/rodent.bin',
        '/personalities/basic.ini',
        '/personalities/default.txt',
        ...getMappedPersonalityFiles().map((filename) => `/personalities/${filename}`),
      ];
      const files = requiredFiles.map((path) => {
        const stat = FS.stat(path);
        if (stat.size <= 0) throw new Error(`Missing or empty Rodent asset: ${path}`);
        return { path, size: stat.size };
      });
      FS.init(readInputCharacter, emitOutputCharacter, emitOutputCharacter);
      self.postMessage({ type: 'data-ready', files });
    }],
    postRun: [() => self.postMessage({ type: 'finished' })],
  };
  importScripts(engineScriptUrl);
}

self.onmessage = ({ data }) => {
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
};
