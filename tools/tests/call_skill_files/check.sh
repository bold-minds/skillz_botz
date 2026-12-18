#!/bin/sh
# A check that prints the next line of says.txt each time it runs, and passes when that line is `FAILS: 0`.
echo >> runs.txt
line=$(sed -n "$(wc -l < runs.txt)p" says.txt)
echo "$line"
test "$line" = "FAILS: 0"
