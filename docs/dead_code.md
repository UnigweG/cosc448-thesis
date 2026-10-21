# Dead code

Two measures, both reported per thousand lines so repositories of different size compare.

## SonarQube (all analysed languages): `scripts/04c_dead_code.py`

Open and confirmed issues on the rules in `config/dead_code_rules.csv`, divided by KLOC (ncloc).
Every key was checked against the running server (`results/dead_code_rules.csv` records, per
key, that it exists and whether the default quality profile of its language activates it).
The server used for the report is SonarQube 26.9.0 (the version of D1).

| Concept | Rule keys (language:rule) | What it finds |
|---|---|---|
| Unused local variables | `S1481` (Python, Java, JavaScript, C#) | a variable (or, in JavaScript, a function) declared in a scope and never read. **No TypeScript rule exists on the server** (checked with `/api/rules/search`; `javascript:S1481` only reports files of language `js`), so TypeScript files contribute nothing to this concept |
| Unused assignments (dead stores) | `S1854` (Python, Java, JavaScript, TypeScript) | a value assigned and then overwritten or never read |
| Unused imports | `S1128` (Java, JavaScript, TypeScript) | an import that is never referenced (the rule's title is "Unnecessary imports"). `python:S1128` exists on the server but is in no quality profile, so Python imports are not counted; see vulture below |
| Unreachable code | `S1763` (Python, JavaScript, TypeScript), `S2583` (Java) | statements after return/throw/break, and branches whose condition is constant |
| Unused private members and other unused declarations (column `dead_unused_private_members`) | `S1068`, `S1144`, `S3985`, `S4487`, `S5603`, `S1065`, `S2326`, `S6441` | private fields, methods, classes, attributes, labels, type parameters and React methods nothing uses |

**Headline total** = the issues on the concepts above. They were chosen because the rule is
active in the default quality profile of *every* language in the corpus. Two further dead-code
concepts are reported separately because the JavaScript and TypeScript default profiles leave
them off, which would make Python and Java repositories look worse by construction:

* commented-out code (`S125`): counted in `supp_commented_out`, metric `commented_out_per_kloc`
* unused function parameters (`S1172`): counted in `supp_unused_params`

Limits: SonarQube only sees what its rules cover (no cross-file "this exported function is never
imported" analysis); `S1763` and `S2583` are typed BUG, so those issues are also in the bug count
(about the same few issues in both). Rules are not applied to files in the excluded folders.

## vulture (Python only): `scripts/05b_vulture.py`

`vulture` (confidence >= 60, its default) over the git-tracked Python files, scanned together as
one project. It reports unused imports, variables, functions, classes, methods, attributes and
unreachable code, including whole-project use, which the SonarQube rules do not. It is a heuristic:
names used only dynamically (decorators, `getattr`, framework callbacks) can be flagged. Reported
per Python KLOC for the 40 repositories with at least 500 Python SLOC, and labelled as
Python-only wherever it appears.
