// Runs before "firebase deploy --config firebase.gmp-test.json" (or firebase.render-test.json) sends anything; a non-zero exit stops the deployment.
// The deny-all rules of that file would lock the DMS apps out of their database.
"use strict";
const project = (process.env.GCLOUD_PROJECT || "").toLowerCase();
const production = ["dmsa-d5604"];               // Documentation/GMP_REMAINING_BLOCKERS.md: never used for tests
const alsoRefused = process.argv.slice(2);       // firebase.render-test.json also names gmp-verification-test
if (!project || production.includes(project) || alsoRefused.includes(project)) {
  console.error(`REFUSED: ${project || "no project"}: these files are only for GMP's own test project.`);
  process.exit(2);          // not 1: on Windows the Firebase CLI reports 1 as "command not found"
}
