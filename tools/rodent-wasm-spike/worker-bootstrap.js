function reportStage(stage) {
  self.postMessage({ type: 'stage', stage });
}

reportStage('worker-bootstrap-loaded');

try {
  importScripts('./engine-worker.js');
  reportStage('engine-worker-imported');
} catch (error) {
  self.postMessage({
    type: 'error',
    message: `Worker bootstrap failed: ${error instanceof Error ? error.message : String(error)}`,
  });
}
