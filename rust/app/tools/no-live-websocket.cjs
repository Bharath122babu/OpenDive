// Test-only preload. Any non-injected use of the unavailable ws dependency
// fails immediately. The original tests supply their own fake sockets.
const Module=require('node:module');const load=Module._load;
Module._load=function(id,...args){if(id==='ws')return class{constructor(){throw Error('Live WebSocket unavailable in offline test harness');}};return load.call(this,id,...args);};
