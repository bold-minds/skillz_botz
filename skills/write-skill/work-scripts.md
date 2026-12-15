# Read the old scripts

Much of what an old skill holds its work to is said only in its scripts. Write each such rule in `{sources}/old-rules.json`, so it gets a ruling of its own.

1. Read `{sources}/old-units.json`. It lists every unit: a script in `{sources}/old`, `<script>:`, and each of its functions, `<script>:<function>`, with its first and last line. Two functions may share a name; their lines tell them apart. `<script>:` covers what is outside the functions: the docstring, the constants, the code that runs them.
2. Read each script whole, and find its rules: what makes it fail or warn, a limit, a list of allowed values, a pattern, a form it asks for.
3. Write each rule as one item of the JSON list in `{sources}/old-rules.json`:

   ```json
   [
     {"unit": "<unit>", "line": <the script's line that holds it>, "rule": "<the rule>", "reads": "output"},
     {"unit": "<unit>", "line": <the unit's first line>, "none": "<why it holds no rule>"}
   ]
   ```

   - `rule` says the rule in full, in plain words, so it can be followed without the script: the number, the values or the pattern, never a constant's name.
   - One rule an item. Give it once: where a constant holds its value, at the constant's line, with the unit `<script>:`.
   - `reads` is what the script looks at to decide it: `output`, what the skill makes; `inputs`, what the skill is given; `steps`, what was done on the way, such as a log, the commands run or their order.
   - A unit that holds no rule, or only applies one given at another line, gets a `none`.
4. With many units, write the file one script at a time. An item already there stands.
