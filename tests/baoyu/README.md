# Offline skill regression tests

Run `python tests/baoyu/regression.py -v` from the repository root. Use Python 3.10 or newer with Pillow, Bun on PATH and the skills’ installed runtime dependencies. The PDF content checks also resolve `pdf-lib` from the repository root. The tests use temporary directories and do not require a real account, API key or external service. Use a disposable environment with networking disabled, especially for negative authorization tests.

Run the individual `*.test.ts` files under each skill with `node --import tsx --test <files>` with Node.js 22+ and tsx installed. Provider and browser state fixtures are synthetic. No live submission, login, generation, or platform availability is verified.

The guide checks cover documented defaults, ordering and file paths. They cannot predict the outputs of a particular model or live website.
