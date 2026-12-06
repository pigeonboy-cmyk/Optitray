// Bridge between the popup page and the Python host.
// Exposes the same window.tray interface the page used under Electron, so app.js is unchanged.
//
// Calls go straight to WebView2's message channel in pywebview's [name, jsonArgs, id] format.
// pywebview's own generated API needs eval (new Function), which our CSP forbids, so the host
// registers its functions as hidden and this file is the only caller.
(function () {
  'use strict';
  const listeners = { openTool: [], pinned: [] };
  let seq = 0;

  function call(name, ...args) {
    const wv = window.chrome && window.chrome.webview;
    if (!wv) return;
    const id = 'ot' + (++seq);
    // pywebview reports the return value through this table; keep it from throwing.
    const pv = window.pywebview;
    if (pv && pv._returnValuesCallbacks) {
      const table = (pv._returnValuesCallbacks[name] = pv._returnValuesCallbacks[name] || {});
      table[id] = () => { delete table[id]; };
    }
    wv.postMessage([name, JSON.stringify(args), id]);
  }

  window.tray = Object.freeze({
    hide: () => call('hide'),
    quit: () => call('quit'),
    menu: () => call('menu'),
    setPinned: (v) => call('set_pinned', v === true),
    onOpenTool: (fn) => { listeners.openTool.push(fn); },
    onPinned: (fn) => { listeners.pinned.push(fn); },
  });

  // Called by the host with evaluate_js. Arguments are JSON-encoded by Python.
  Object.defineProperty(window, '__optitray', {
    value: Object.freeze({
      openTool: (id) => listeners.openTool.forEach((fn) => fn(String(id))),
      pinned: (v) => listeners.pinned.forEach((fn) => fn(v === true)),
    }),
  });
})();
