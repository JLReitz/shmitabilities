# Set up knowledge

1. Select the Python 3.9 or later environment that runs `knowledge-cli` and the `shmitty-knowledge` MCP server. Check each required Python package version in that environment:

   ```bash
   python3 - <<'PY'
   from importlib.metadata import version

   required = {
       "PyYAML": "6.0.3",
       "rdflib": "7.6.0",
       "owlrl": "7.6.2",
       "JPype1": "1.5.2",
   }
   for distribution, expected in required.items():
       actual = version(distribution)
       assert actual == expected, f"{distribution}: expected {expected}, found {actual}"
   PY
   ```

2. Install the required Python packages when the check fails, then repeat the check:

   ```bash
   python3 -m pip install PyYAML==6.0.3 rdflib==7.6.0 owlrl==7.6.2 JPype1==1.5.2
   ```

3. Run `java -version` and confirm Java 8 or later. Use `shmitty-system-manager` to install or update Java when the check fails.
4. Place the packaged HermiT OWL API JAR in a stable local path and set `SHMIT_OWL_JAR` to its absolute path before starting the client or running ontology operations. Check that the selected file exists:

   ```bash
   python3 -c 'import os; from pathlib import Path; path = Path(os.environ["SHMIT_OWL_JAR"]); assert path.is_file(), path'
   ```

5. Confirm the selected interface: run `knowledge-cli --help` when using the CLI, or confirm that the client exposes `knowledge_validate` and the read operations when using MCP.
6. Choose one directory as the knowledge root. Set `SHMIT_KNOWLEDGE_ROOT` to that directory or keep its path available for an explicit CLI option or MCP `root` argument.
7. Create `index.md` in that directory with the frontmatter example below. Choose the consistency values for this tree. Leave the navigation body ready to link new topics and source domains.
8. Create `ontology.ttl` at the root. Start with the prefixes and Shared vocabulary that apply throughout the tree. Use `@prefix sk: <urn:shmitty:knowledge:> .` when the module uses `sk:role` or `sk:plainTag`. An empty Turtle module is sufficient until the first topic needs shared terms.
9. Create `sources/index.md` and `tools/index.md` as navigation documents. Add their contents links when source domains and tools are added. Keep ontology modules out of these directories.
10. Create the first topic when there is knowledge to place. Add `<topic>/index.md` as a Topic Concept with a `topic_tag` in its tags, and add `<topic>/ontology.ttl` declaring the matching class. Give the class a meaningful axiom or requirement. Add the topic to the root navigation, then follow [Add knowledge](add-knowledge.md) for its Concepts and References.
11. Validate the complete tree through the selected interface. Run `knowledge-cli validate --root <tree-root>` or call `knowledge_validate` with the same root. Resolve every finding, repeat validation, and confirm that the operation publishes `index.json`.
12. Inspect the published tree with `ontology terms`, `verify`, and the other operations in [Evaluate and verify knowledge](knowledge-cli.md).

The initial tree has this shape:

```text
<tree-root>/
  index.md
  ontology.ttl
  sources/
    index.md
  tools/
    index.md
```

Start `index.md` with this frontmatter:

```yaml
---
knowledge_format_version: "1.0"
investment:
  consistency:
    model: gamma-poisson
    time_unit: day
    alpha: 1.0
    beta: 365.0
    horizon: 30.0
---
```

The consistency fields are required policy choices; the numbers above are starter values, not implicit defaults. Omitting `confidence.required` gives `false`. Omitting `ontology.term_tags` disables unmatched-tag reporting. Omitting `investment.connection` disables connection investment. Add these optional fields when the tree needs their behavior.

The root `index.md`, `sources/index.md`, and `tools/index.md` are support documents. A topic index, source-domain index, or tool index becomes a knowledge document when its directory is created.
