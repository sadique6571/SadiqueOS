#!/bin/bash
set -eu
cd "$(dirname "$0")"
testfile=$(mktemp --suffix=.ts)
trap 'rm -f "$testfile"' EXIT
cat Csv.ets > "$testfile"
cat >>"$testfile" <<'TEST'
import assert from 'node:assert/strict'
const table=parseSheet('نام,Amount,Notes\r\nAli,5,"one, two"\r\nSara,10,"a ""quote""\nand newline"\r\n')
assert.equal(table[0][0],'نام')
assert.equal(table[1][2],'one, two')
assert.equal(table[2][2],'a "quote"\nand newline')
assert.deepEqual(parseSheet(formatSheet(table)),table)
assert.throws(()=>parseSheet('x,'.repeat(26)))
assert.throws(()=>parseSheet('a\n'.repeat(201)))
assert.throws(()=>parseSheet('"unfinished'))
console.log("Passed CSV quoted fields, Urdu, line breaks, limits and round trip")
TEST
node --experimental-strip-types "$testfile"
