# Working with the metrics standard

Read this before changing any metrics library.

- This repository defines behavior that libraries share. If a library and this
  repository disagree, the library is wrong unless the standard is changed here.
- Change the standard first. Open the pull request here, prove it with a branch
  of at least one library, merge it, then update the libraries.
- A change to what is stored in Redis affects every library sharing that store.
  Say in the pull request whether existing data still works.
- Never edit a library's copy of a fixture. Change it here and copy it again
  from the merged commit.
- Before adding or changing a built-in metric in a library, change
  [built-in-metrics.md](built-in-metrics.md). When a library catches up, remove
  its row from "Not done yet" there.
- A new language gets a page in `languages/` once its library's CI passes the
  fixtures. The README says whether the library is released.
- Do not describe a library as supporting something until its CI runs the
  fixtures for it.
- Keep library code out of this repository.
