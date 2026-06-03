// Patch photo-0.6.js to expose get_num and scramble_image_for_new
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const js = fs.readFileSync(path.join(__dirname, 'temp', 'photo-0.6.js'), 'utf8');

// Find the eval statement and patch it to capture the result
// The pattern is: eval(function(...){...}(encoded, 62, 86, table, 0, {}))
// We'll replace eval with a function that captures the result

// Mock browser
global.window = global;
global.document = {
    createElement: function(tag) {
        if (tag === 'canvas') {
            return {
                width: 0, height: 0,
                style: {},
                tagName: 'CANVAS',
                getContext: function() {
                    return {
                        clearRect: function() {},
                        drawImage: function() {}
                    };
                }
            };
        }
        return { style: {}, tagName: tag.toUpperCase() };
    }
};
global.$ = function(sel) {
    if (typeof sel === 'object') return { 
        next: function() { return []; },
        attr: function() { return ''; },
        hide: function() {}
    };
    return { length: 0 };
};
global.console = console;
global.btoa = function(s) { return Buffer.from(s).toString('base64'); };

// Patch: replace eval with a function that stores result
let evaledCode = '';
global._captureEval = function(code) {
    evaledCode = code;
    return vm.runInThisContext('(' + code + ')');
};

// Replace eval(...) with _captureEval(...)
let patchedJs = js.replace(/eval\(function/, '_captureEval(function');
try {
    vm.runInThisContext(patchedJs);
} catch(e) {
    console.log('Exec error (expected):', e.message.substring(0, 200));
}

console.log('=== FULL Evaled Code ===');
console.log(evaledCode);
console.log('=== END ===');

// Also write to file
fs.writeFileSync(path.join(__dirname, 'temp', 'decoded_full.js'), evaledCode, 'utf8');
console.log('Written to temp/decoded_full.js');

// Search for get_num definition
if (evaledCode.includes('function get_num')) {
    let idx = evaledCode.indexOf('function get_num');
    console.log('\nFound get_num at offset', idx, ':', evaledCode.substring(idx, idx + 500));
}
