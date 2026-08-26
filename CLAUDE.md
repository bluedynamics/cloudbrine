# Working in cloudbrine

## Always work in a git worktree

**Never work directly in `sources/<project>/`.** That checkout stays on `main`
and is shared. Create a worktree for every piece of work, however small.

```bash
cd sources/<project>
git worktree add ../<project>-wt/<branch-name> -b <branch-name>
```

Convention: worktrees live in `sources/<project>-wt/<branch-name>`, a sibling of
the project checkout. Several may exist at once, and that is the point.

**Why this is not optional.** Multiple agents work these subprojects in
parallel. A shared checkout means one agent's `git checkout` pulls the ground
out from under another mid-edit, and the damage is silent: the second agent
keeps writing files into a tree that is no longer the branch it thinks it is.
Clean branch hygiene does not help — the collision is over the working
directory, not over history.

The shared checkout in `sources/<project>/` should be left on `main` so it is
never the thing anyone is mid-edit on.

When the work is merged, remove the worktree:

```bash
cd sources/<project>
git worktree remove ../<project>-wt/<branch-name>
```

## Each subproject is its own repository

`sources/<name>` is an independent git repo with its own remote. Always `cd`
into the right one before any `git`, `gh` or `make` invocation. Running them
from the workspace root operates on the cloudbrine repo instead, which is
almost never what is meant.

## Docker

Use the local `default` Docker context. Do not use the remote `groot` ssh
context.
