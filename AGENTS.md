# Working on Tadvidya

- Use the [product vision](docs/product/vision.md) for product decisions and the [README](README.md) for local setup and verification commands.
- For the Scala-to-Python migration, work on a feature branch. Run the same end-to-end regression suite against both backends before merging. Use a disposable PostgreSQL database because the suite creates song records.
- Stage specific files for the task and commit coherent, verified changes. Push when the task calls for it. Check the staged diff before committing and preserve unrelated work.
- In the local checkout that has Codex Git approvals configured, use `git -C <absolute-repo-root> add -- <paths>` and `git -C <absolute-repo-root> tadvidya-commit "<message>"`. For an authorized push to `origin/master`, use `git -C <absolute-repo-root> tadvidya-push`. These local aliases take one commit message and zero push arguments, respectively.
