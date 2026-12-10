// Browser call to The Last Line through the Twilio Voice JavaScript SDK.
// The token comes from /token; the call goes to our TwiML App, which starts Conversation Relay.
(function () {
  "use strict";

  const board = document.getElementById("board");
  const form = document.getElementById("call-form");
  const codeInput = document.getElementById("code");
  const callButton = document.getElementById("call");
  const hangupButton = document.getElementById("hangup");
  const statusLine = document.getElementById("status");
  const countdown = document.getElementById("countdown");
  const closing = countdown.parentElement;

  let device = null;
  let activeCall = null;

  // A link like /call#<code> fills in the exchange code (the Devpost testing link). The part after # is
  // never sent to the server, so the code stays out of logs; it is also cleared from the address bar.
  if (location.hash.length > 1) {
    codeInput.value = decodeURIComponent(location.hash.slice(1).replace(/^code=/, ""));
    history.replaceState(null, "", location.pathname + location.search);
  }

  // --- the station clock: the story's night, not the viewer's -------------------
  // It reads 23:52 when the page opens and runs in real seconds, so a five-minute call ends near
  // midnight, as Elias says, in every time zone. It stops at midnight.

  function pad(n) { return String(n).padStart(2, "0"); }

  const CLOCK_START_S = 23 * 3600 + 52 * 60;
  const MIDNIGHT_S = 24 * 3600;
  const opened = Date.now();

  function tick() {
    const now = Math.min(MIDNIGHT_S, CLOCK_START_S + Math.floor((Date.now() - opened) / 1000));
    const shown = now % MIDNIGHT_S;
    countdown.textContent = pad(Math.floor(shown / 3600)) + ":" + pad(Math.floor(shown / 60) % 60) + ":" + pad(shown % 60);
    closing.classList.toggle("near", MIDNIGHT_S - now < 180);
  }
  tick();
  setInterval(tick, 1000);

  // --- board state: idle, ringing, connected, ended --------------------------

  function setState(state) {
    board.classList.remove("state-idle", "state-ringing", "state-connected", "state-ended");
    board.classList.add("state-" + state);
    // The operator answers first. Later connections arrive as "exchange:connection" events.
    if (state === "connected") showConnection("elias", 0);
    else showConnection(null, 0);
  }

  // Character keys map to jacks on the board; she is the unmarked jack.
  const JACK = { elias: "operator", conductor: "conductor", stationmaster: "stationmaster", passenger: "unmarked" };

  function showConnection(character, linesUsed) {
    const jackName = character ? JACK[character] : null;
    document.querySelectorAll(".jack").forEach(function (jack) {
      jack.classList.toggle("active", jack.dataset.person === jackName);
    });
    document.querySelectorAll(".lamp").forEach(function (lamp) {
      lamp.classList.toggle("spent", Number(lamp.dataset.line) <= linesUsed);
    });
  }

  // Sent by the practice line, which has no Twilio call.
  document.addEventListener("exchange:connection", function (event) {
    if (event.detail) showConnection(event.detail.character, event.detail.linesUsed || 0);
  });

  // A switchboard update from the server: {"type": "switchboard", "character": ..., "linesUsed": n}.
  // Content may arrive parsed or as a JSON string; anything else is ignored.
  function onSwitchboard(content) {
    let data = content;
    if (typeof data === "string") {
      try { data = JSON.parse(data); } catch (e) { return; }
    }
    if (!data || data.type !== "switchboard" || !Object.prototype.hasOwnProperty.call(JACK, data.character)) return;
    const used = Number(data.linesUsed);
    showConnection(data.character, Number.isInteger(used) && used >= 0 && used <= 3 ? used : 0);
  }

  function setStatus(text) {
    statusLine.textContent = text;
  }

  function setInCall(inCall) {
    callButton.disabled = inCall;
    hangupButton.disabled = !inCall;
    codeInput.disabled = inCall;
  }

  async function getToken(code) {
    const response = await fetch("/token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: code }),
    });
    if (response.status === 401) throw new Error("That exchange code is not recognised.");
    if (!response.ok) throw new Error("The exchange is not taking calls right now.");
    return (await response.json()).token;
  }

  function cleanUp(message, endedState) {
    activeCall = null;
    if (device) {
      device.destroy();
      device = null;
    }
    setInCall(false);
    setStatus(message);
    setState(endedState ? "ended" : "idle");
  }

  // The line behind the receiver. Normally Twilio; on a local practice server, the
  // practice line (backend/practice, never deployed) sets window.PracticeLine instead.
  // Both return a call object with on("accept" | "disconnect" | "cancel" | "error") and disconnect().
  const practice = window.PracticeLine || null;

  async function openLine(code) {
    if (practice) return practice.connect();
    const token = await getToken(code);
    device = new Twilio.Device(token, { codecPreferences: ["opus", "pcmu"], closeProtection: true });
    device.on("error", function (error) { setStatus("The line crackled: " + error.message); });
    setStatus("Ringing the exchange...");
    return device.connect();
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (!practice && !codeInput.value.trim()) {
      setStatus("The operator needs your exchange code before he can put you through.");
      codeInput.focus();
      return;
    }
    if (!practice && (typeof Twilio === "undefined" || !Twilio.Device)) {
      setStatus("The line could not be reached. Check your connection and reload the page.");
      return;
    }
    setInCall(true);
    setState("ringing");
    setStatus("Asking the exchange for a line...");
    try {
      activeCall = await openLine(codeInput.value.trim());
      activeCall.on("accept", function () {
        setState("connected");
        setStatus("You are on the line. Speak to the operator.");
      });
      // The server tells the page who is on the line as each session starts (Twilio Call Message Events).
      activeCall.on("messageReceived", function (message) { onSwitchboard(message && message.content); });
      activeCall.on("disconnect", function () { cleanUp("The line has gone quiet.", true); });
      activeCall.on("cancel", function () { cleanUp("The call did not go through.", false); });
      activeCall.on("error", function (error) { setStatus("The line crackled: " + error.message); });
    } catch (error) {
      cleanUp(error.message || "The call did not go through.", false);
    }
  });

  hangupButton.addEventListener("click", function () {
    if (activeCall) activeCall.disconnect();
    else cleanUp("The line is quiet.", false);
  });
})();
