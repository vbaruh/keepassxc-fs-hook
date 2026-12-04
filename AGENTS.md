# AGENTS.md

## Rule of thumb

If something is unclear, then ask!
Never assume!

## Project domain

Check the README.md

## Project Setup and Management

- Python is 3.13
- Dependency management: `uv` and `pyproject.toml` are used
- Adding new dependency: use `uv add`
- Running the app can be done with: `uv run python3 -m app ...`
- Branching: Branch from `main` as `<author-name>/<feature>`
- Do not commit in `main` open pull requests

## Unit tests

- pytest is used for unit testing
- the tests should be added in the `tests/` subfolder
- the tests can be started with `uv run pytest`


## Constraints

- Ask before adding any external dependency.

## Ignore

Treat everything in `.gitignore` as off-limits to read or edit.
On top of that, never open:

- Secrets and `.env` files
- Large data files unrelated to the current task
- Vendored or generated code

## Behavioral guidelines

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

When handling exceptions:
- handle specific exception types
- do not swallow exceptions unless it is asked for

The tests:
* Every changed line should trace directly to the user's request.
* A new change should not bring any unused code


### 4. Python coding conventions

* Use single quotes for strings, double quotes for python docs
* Python functions should have type hints.
* When using type hints avoid using union types, use dedicated types like Optional
* Avoid using tuples with more than 2 elements for function arguments
  or return types, instead use dataclasses
