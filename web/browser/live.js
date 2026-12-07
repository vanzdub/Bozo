// The one shared Bozo (DESIGN.md section 39). With `repo` set, every visitor sees the same Bozo:
// the one GitHub wakes up (tools/wake.py) and saves on the `bozo-live` branch. Leave `repo`
// empty to go back to a separate Bozo in each browser.
// `firebase` is his mailbox (robot/mailbox.py). These two values are public by design (the
// Firestore rules in firebase/firestore.rules are what protect it); no secret goes here.
window.BOZO_LIVE = {
  repo: "vanzdub/Bozo",
  branch: "bozo-live",
  firebase: { projectId: "bozo-780db", apiKey: "AIzaSyB0A0YKQdfbQ6w1TuBRmqZq44tRx_nXQp8" },
};
