# Read the old scripts

Many of the rules an old skill holds its work to are written only in its scripts. Write each of those rules in `{sources}/old-rules.json`, so it gets its own ruling.

1. Read `{sources}/old-units.json`. It lists every unit, with its first and last line. Each script in `{sources}/old` is a unit, written `<script>:`, and so is each of its functions, written `<script>:<function>`. Two functions can have the same name, and their line numbers tell them apart. The `<script>:` unit covers everything outside the functions: the docstring, the constants and the code that calls the functions.
2. Read each script in full and find its rules: what makes it fail or warn, a limit, a list of allowed values, a pattern, or a format it requires.
3. Write each rule as an item in the JSON list in `{sources}/old-rules.json`:

   ```json
   [
     {"unit": "<unit>", "line": <the line of the script that contains it>, "rule": "<the rule>", "reads": "output"},
     {"unit": "<unit>", "line": <the unit's first line>, "none": "<why it has no rule>"}
   ]
   ```

   - `rule` states the rule in full and in plain words, so someone can follow it without the script. Give the actual number, values or pattern, never the name of a constant.
   - Put one rule in each item, and list each rule only once. When a constant holds the rule's value, list the rule at the constant's line, under the unit `<script>:`.
   - `reads` says what the script looks at to decide whether the rule is met: `output` for what the skill makes, `inputs` for what the skill is given, and `steps` for what was done along the way, such as a log, the commands that ran or their order.
   - A unit that has no rule, or only applies a rule set on another line, gets a `none` item instead.
4. When there are many units, write the file one script at a time. Leave any item that is already there as it is.
