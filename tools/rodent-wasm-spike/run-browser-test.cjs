'use strict';

const fs = require('node:fs');
const path = require('node:path');
const puppeteer = require('puppeteer-core');

const DEFAULT_BROWSER_TIMEOUT = '120s';
const MAX_INNER_TIMEOUT_FRACTION = 0.75;

let browser;
let page;
let terminationStarted = false;

function timeoutMilliseconds(value) {
  const match = /^(\d+(?:\.\d+)?)(s|m|h|d)?$/.exec(value);
  if (!match) {
    throw new Error(`Invalid RODENT_SPIKE_BROWSER_TIMEOUT: ${value}`);
  }

  const units = { s: 1000, m: 60_000, h: 3_600_000, d: 86_400_000 };
  const milliseconds = Number(match[1]) * units[match[2] || 's'];
  if (!Number.isFinite(milliseconds) || milliseconds <= 0) {
    throw new Error(`RODENT_SPIKE_BROWSER_TIMEOUT must be positive: ${value}`);
  }
  return milliseconds;
}

function writeArtifact(filename, contents) {
  if (!filename) return;
  fs.mkdirSync(path.dirname(filename), { recursive: true });
  fs.writeFileSync(filename, contents, 'utf8');
}

async function reportDom(reason) {
  console.error(`Browser test ${reason}; capturing current DOM.`);
  if (!page) {
    console.error('DOM unavailable: the page was not created.');
    return;
  }

  let timer;
  try {
    const dom = await Promise.race([
      page.content(),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error('DOM capture timed out.')), 1000);
      }),
    ]);
    const filename = process.env.RODENT_SPIKE_DOM_OUTPUT;
    writeArtifact(filename, `${dom}\n`);
    if (filename) console.error(`DOM saved to ${filename}`);
    console.error(`--- Browser DOM (${reason}) ---\n${dom}\n--- End browser DOM ---`);
  } catch (error) {
    console.error(`DOM capture failed: ${error instanceof Error ? error.message : String(error)}`);
  } finally {
    clearTimeout(timer);
  }
}

function recordBrowserDiagnostics(targetPage) {
  targetPage.on('console', (message) => {
    console.info(`[page console ${message.type()}] ${message.text()}`);
  });
  targetPage.on('pageerror', (error) => {
    console.error(`[pageerror] ${error.stack || error.message}`);
  });
  targetPage.on('workercreated', (worker) => {
    console.info(`[worker created] ${worker.url()}`);
  });
  targetPage.on('workerdestroyed', (worker) => {
    console.info(`[worker destroyed] ${worker.url()}`);
  });
}

function handleOuterTimeout() {
  if (terminationStarted) return;
  terminationStarted = true;
  void (async () => {
    await reportDom('outer browser deadline reached');
    if (browser) {
      try {
        await browser.close();
      } catch (error) {
        console.error(`Chrome close after timeout failed: ${error instanceof Error ? error.message : String(error)}`);
      }
    }
    process.exit(124);
  })();
}

async function runBrowserTest() {
  const executablePath = process.env.CHROME_BIN;
  if (!executablePath || !fs.existsSync(executablePath)) {
    throw new Error('Set CHROME_BIN to the installed headless Chrome executable.');
  }

  const outerTimeout = process.env.RODENT_SPIKE_BROWSER_TIMEOUT || DEFAULT_BROWSER_TIMEOUT;
  const outerTimeoutMs = timeoutMilliseconds(outerTimeout);
  if (outerTimeoutMs < 1000) {
    throw new Error('RODENT_SPIKE_BROWSER_TIMEOUT must be at least one second.');
  }
  const innerBudgetMs = Math.floor(outerTimeoutMs * MAX_INNER_TIMEOUT_FRACTION);
  const launchTimeoutMs = Math.max(1, Math.floor(innerBudgetMs * 0.1));
  const navigationTimeoutMs = Math.max(1, Math.floor(innerBudgetMs * 0.1));
  const statusTimeoutMs = Math.max(1, innerBudgetMs - launchTimeoutMs - navigationTimeoutMs);
  const url = process.env.RODENT_SPIKE_URL || 'http://127.0.0.1:8765/harness/index.html';

  browser = await puppeteer.launch({
    browser: 'chrome',
    executablePath,
    headless: true,
    timeout: launchTimeoutMs,
    args: ['--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage'],
  });

  page = await browser.newPage();
  recordBrowserDiagnostics(page);
  const response = await page.goto(url, {
    waitUntil: 'domcontentloaded',
    timeout: navigationTimeoutMs,
  });
  if (response && !response.ok()) {
    throw new Error(`Harness navigation failed with HTTP ${response.status()}.`);
  }
  writeArtifact(
    process.env.RODENT_SPIKE_DOM_OUTPUT,
    `${await page.content()}\n`,
  );

  await page.waitForFunction(
    () => ['passed', 'failed'].includes(document.documentElement?.dataset.status),
    { timeout: statusTimeoutMs, polling: 'mutation' },
  );
  const status = await page.evaluate(() => document.documentElement.dataset.status);
  const results = await page.$eval('#results', (element) => element.textContent);
  const dom = await page.content();

  writeArtifact(process.env.RODENT_SPIKE_DOM_OUTPUT, `${dom}\n`);
  writeArtifact(process.env.RODENT_SPIKE_SUMMARY_OUTPUT, `${results.trimEnd()}\n`);
  console.info(`Harness status: ${status}`);
  console.info(results.trimEnd());
  if (status !== 'passed') throw new Error('Browser harness reported terminal failure status.');
}

process.on('SIGTERM', handleOuterTimeout);

runBrowserTest()
  .catch(async (error) => {
    await reportDom('failed or timed out');
    console.error(error instanceof Error ? error.stack : String(error));
    process.exitCode = 1;
  })
  .finally(async () => {
    if (browser) {
      try {
        await browser.close();
      } catch (error) {
        console.error(`Chrome close failed: ${error instanceof Error ? error.message : String(error)}`);
        process.exitCode = 1;
      }
    }
  });
