/* Render locally processed event scenes with Leaflet. */
(function (global) {
  'use strict';

  const ownScript = document.currentScript;
  const assetBase = new URL('.', ownScript ? ownScript.src : document.baseURI);
  let dependencyPromise;

  function fail(message, cause) {
    const error = new Error(message);
    if (cause) error.cause = cause;
    return error;
  }

  function withTimeout(promise, milliseconds, message, signal) {
    return new Promise(function (resolve, reject) {
      let finished = false;
      const end = function (callback, value) {
        if (finished) return;
        finished = true;
        clearTimeout(timer);
        if (signal) signal.removeEventListener('abort', abort);
        callback(value);
      };
      const abort = function () { end(reject, fail('The Sentinel-2 request was cancelled.')); };
      const timer = setTimeout(function () { end(reject, fail(message)); }, milliseconds);
      if (signal) {
        if (signal.aborted) { abort(); return; }
        signal.addEventListener('abort', abort, { once: true });
      }
      Promise.resolve(promise).then(function (value) { end(resolve, value); }, function (error) { end(reject, error); });
    });
  }

  function loadScript(path, isReady) {
    if (isReady()) return Promise.resolve();
    return new Promise(function (resolve, reject) {
      const script = document.createElement('script');
      script.src = new URL(path, assetBase).href;
      script.async = true;
      script.onload = function () {
        if (isReady()) resolve();
        else reject(fail('The high-resolution map library could not start. Reload the page and try again.'));
      };
      script.onerror = function () {
        script.remove();
        reject(fail('The high-resolution map library could not load. Reload the page and try again.'));
      };
      document.head.appendChild(script);
    });
  }

  async function dependencies() {
    if (!global.L) throw fail('The map has not finished loading. Please try again.');
    if (!dependencyPromise) {
      dependencyPromise = (async function () {
        await loadScript('vendor/georaster-1.6.0.min.js', function () { return typeof global.parseGeoraster === 'function'; });
        await loadScript('vendor/georaster-layer-for-leaflet-4.1.2.min.js', function () { return typeof global.GeoRasterLayer === 'function'; });
      })().catch(function (error) { dependencyPromise = undefined; throw error; });
    }
    return dependencyPromise;
  }

  function rgbColor(raster) {
    const nodata = raster.noDataValue;
    return function (values) {
      if (!values || values.length < 3) return null;
      const r = values[0], g = values[1], b = values[2];
      if (![r, g, b].every(Number.isFinite)) return null;
      // Sentinel TCI is rendered uint8 RGB. All-zero background is no-data; an individual zero channel is valid.
      if ((r === 0 && g === 0 && b === 0) ||
          (nodata !== undefined && nodata !== null && r === nodata && g === nodata && b === nodata)) return null;
      const channel = function (value) { return Math.max(0, Math.min(255, Math.round(value))); };
      return 'rgb(' + channel(r) + ',' + channel(g) + ',' + channel(b) + ')';
    };
  }

  function renderRaster(raster, options) {
    const layer = new global.GeoRasterLayer({
      georaster: raster,
      pane: options.pane || 'overlayPane',
      opacity: options.opacity === undefined ? 1 : options.opacity,
      className: options.className,
      resolution: options.resolution || 128,
      resampleMethod: 'nearest',
      pixelValuesToColorFn: rgbColor(raster),
      // A/B comparisons must never reuse canvas nodes from another observation.
      caching: false,
      updateWhenIdle: true,
      updateWhenZooming: false,
      keepBuffer: 1,
      debugLevel: 0,
      attribution: options.attribution
    });
    layer.cache = {};
    if (typeof layer.isSupportedProjection === 'function' && !layer.isSupportedProjection(raster.projection)) {
      throw fail('This scene uses a map projection that could not be displayed. Choose another scene.');
    }
    return layer;
  }

  async function prepareEvent(observation, options) {
    options = options || {};
    const url = new URL(observation.url, global.location.href);
    if (url.origin !== global.location.origin || !/\/api\/scene-raster\/[a-zA-Z0-9_-]+\/(?:a|b|delta)$/.test(url.pathname)) {
      throw fail('The event scene returned an unsupported imagery link.');
    }
    const timeout = AbortSignal.timeout(35000);
    const signal = options.signal && AbortSignal.any ? AbortSignal.any([options.signal, timeout]) : timeout;
    const [response] = await Promise.all([
      fetch(url.href, {signal, redirect: 'error'}),
      withTimeout(dependencies(), 20000, 'The high-resolution libraries took too long to load.', signal)
    ]);
    if (!response.ok) throw fail('The event image is unavailable. Try loading the area again.');
    const data = await response.arrayBuffer();
    const raster = await withTimeout(global.parseGeoraster(data), 35000, 'The event image took too long to decode.', signal);
    if (!raster || raster.numberOfRasters !== 3 || !raster.projection) {
      throw fail('The event image has no usable georeferenced colour data.');
    }
    return renderRaster(raster, {className: 'event-raster',
      attribution: 'Copernicus Sentinel / USGS Landsat · processed event scene'});
  }

  global.HighResComparison = Object.freeze({ prepareEvent: prepareEvent,
    preload: function () { dependencies().catch(function () {}); } });
})(window);
