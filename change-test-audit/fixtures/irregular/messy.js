// Irregular: no semicolons, IIFE, mixed styles, single-line functions
const add=(a,b)=>a+b
function legacyAdd(a,b){return a+b}
;(function(){var x=1})()
module.exports={add,legacyAdd}
