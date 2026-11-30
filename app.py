import os
import re
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="BolKhata — Voice-First Ledger & Expense Splitter")

NUMBER_WORDS: Dict[str, int] = {
    "ek": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "three": 3,
    "char": 4,
    "four": 4,
    "paanch": 5,
    "five": 5,
    "chhe": 6,
    "six": 6,
    "saat": 7,
    "seven": 7,
    "aath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
    "bees": 20,
    "twenty": 20,
    "tees": 30,
    "thirty": 30,
    "chalees": 40,
    "forty": 40,
    "pachaas": 50,
    "fifty": 50,
    "sau": 100,
    "hundred": 100,
    "dedh sau": 150,
    "dhai sau": 250,
    "paanch sau": 500,
    "hazaar": 1000,
    "thousand": 1000,
}

STOP_NAMES = {
    "Paid", "Pay", "Payment", "Send", "Sent", "Give", "Given", "Gave", "Log", "Record",
    "Write", "Note", "Entry", "Entries", "Please", "Just", "Only", "About", "Around",
    "Split", "Add", "Added", "Credit", "Udhar", "Received", "Receive", "Got", "Get",
    "Cut", "Off", "Deduct", "Minus", "Subtract", "Take", "Taken", "Took", "Transfer",
    "Transferred", "Return", "Returned", "Back", "Settle", "Settled", "Total",
    "Rupee", "Rupees", "Rs", "Inr", "Bucks", "Money", "Cash", "Amount",
    "For", "From", "Between", "With", "Into", "Onto", "The", "This", "That",
    "Equally", "Each", "Per", "Person", "People", "Share", "Shares",
    "And", "Aur", "Bhi", "Me", "My", "Naan", "Mujhe", "Mera",
    "Ke", "Ka", "Ki", "Ko", "Se", "Mein", "Par", "Pe",
    "Likh", "Do", "De", "Diya", "Liya", "Aaya", "Gaya", "Bhej", "Karo", "Kar",
    "Pannanum", "Baant", "Vasool", "Jama", "Galat", "Change", "Update", "Edit",
    "Remove", "Delete", "Make", "Instead", "How", "Much", "Does", "Owe", "Kitna",
    "Hua", "Mark", "Account", "Balance", "Due", "Undo", "Clear", "Reset",
    "Hello", "Hey", "Sir", "Madam", "Bhai", "Yaar", "Bro", "Friend",
    "Today", "Yesterday", "Tomorrow", "Morning", "Evening", "Night",
    "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
    "Eleven", "Twelve", "Fifteen", "Twenty", "Thirty", "Forty", "Fifty",
    "Sixty", "Seventy", "Eighty", "Ninety", "Hundred", "Thousand", "Lakh", "Crore",
    "Half", "Quarter", "Zero",
    "Teen", "Char", "Paanch", "Chhe", "Saat", "Aath", "Nau", "Das",
    "Bees", "Tees", "Chalees", "Pachaas", "Sau", "Dedh", "Dhai", "Hazaar"
}

ITEM_KEYWORDS = [
    "milk", "rice", "dinner", "lunch", "breakfast", "groceries", "auto",
    "cab", "chai", "tea", "snacks", "oil", "sugar", "dal", "atta",
    "vegetables", "bill", "rent", "water"
]

EXCLUDED_NAME_TOKENS = STOP_NAMES | {kw.capitalize() for kw in ITEM_KEYWORDS} | {
    w.capitalize() for phrase in NUMBER_WORDS for w in phrase.split()
}


class VoiceRequest(BaseModel):
    transcript: str
    confidence: Optional[float] = 0.95


class Transaction(BaseModel):
    id: str
    contact: str
    items: str
    amount: float
    tx_type: str  # CREDIT_GIVEN | PAYMENT_RECEIVED | SPLIT_EXPENSE
    raw_transcript: str
    timestamp: str


LEDGER_DB: List[Transaction] = [
    Transaction(
        id=str(uuid.uuid4())[:8],
        contact="Ramesh",
        items="Milk, Rice",
        amount=340.0,
        tx_type="CREDIT_GIVEN",
        raw_transcript="Ramesh ke account mein do milk aur ek rice 340 rupees likh do",
        timestamp="Today, 08:15 AM",
    ),
    Transaction(
        id=str(uuid.uuid4())[:8],
        contact="Arun",
        items="Dinner Split (1/3 of ₹450)",
        amount=150.0,
        tx_type="SPLIT_EXPENSE",
        raw_transcript="Arun, Karthik, and naan 450 dinner split pannanum",
        timestamp="Yesterday, 09:40 PM",
    ),
    Transaction(
        id=str(uuid.uuid4())[:8],
        contact="Karthik",
        items="Dinner Split (1/3 of ₹450)",
        amount=150.0,
        tx_type="SPLIT_EXPENSE",
        raw_transcript="Arun, Karthik, and naan 450 dinner split pannanum",
        timestamp="Yesterday, 09:40 PM",
    ),
]


def normalize_indian_numbers(text: str) -> str:
    cleaned = text.lower()
    for phrase, val in sorted(NUMBER_WORDS.items(), key=lambda item: -len(item[0])):
        cleaned = re.sub(rf"\b{re.escape(phrase)}\b", str(val), cleaned)
    return cleaned


def extract_amount(text: str) -> Optional[float]:
    normalized = normalize_indian_numbers(text)
    matches = re.findall(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)", normalized)
    values = [float(m) for m in matches if float(m) > 0]
    return max(values) if values else None


def extract_names(raw_text: str) -> List[str]:
    tokens = re.findall(r"[A-Za-z]+", raw_text)
    names: List[str] = []
    for tok in tokens:
        cap = tok.capitalize()
        if cap not in EXCLUDED_NAME_TOKENS and len(cap) >= 3 and cap not in names:
            names.append(cap)
    return names[:5]


def extract_items(raw_text: str) -> str:
    lower = raw_text.lower()
    matched = [kw.capitalize() for kw in ITEM_KEYWORDS if re.search(rf"\b{kw}\b", lower)]
    return ", ".join(matched) if matched else "Voice Ledger Entry"


def compute_balances() -> Dict[str, float]:
    balances: Dict[str, float] = {}
    for tx in LEDGER_DB:
        balances.setdefault(tx.contact, 0.0)
        if tx.tx_type in ("CREDIT_GIVEN", "SPLIT_EXPENSE"):
            balances[tx.contact] += tx.amount
        elif tx.tx_type == "PAYMENT_RECEIVED":
            balances[tx.contact] -= tx.amount
    return balances


def build_state() -> dict:
    balances = compute_balances()
    to_receive = round(sum(v for v in balances.values() if v > 0), 2)
    to_pay = round(abs(sum(v for v in balances.values() if v < 0)), 2)
    has_key = bool(os.getenv("OPENAI_API_KEY") or os.getenv("WISPR_FLOW_API_KEY"))
    return {
        "to_receive": to_receive,
        "to_pay": to_pay,
        "balances": {k: round(v, 2) for k, v in balances.items()},
        "transactions": [tx.model_dump() for tx in reversed(LEDGER_DB)],
        "ai_status": "Optional cloud key set" if has_key else "Offline Indian Voice Parser (key not set)",
    }


@app.get("/api/state")
def get_state():
    return build_state()


@app.post("/api/voice")
def process_voice(req: VoiceRequest):
    transcript = req.transcript.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Transcript cannot be empty")

    if req.confidence is not None and req.confidence < 0.70:
        return {
            "status": "retry",
            "spoken_reply": "Background noise was high—please repeat just the name and amount.",
            "state": build_state(),
        }

    lower = transcript.lower()
    balances = compute_balances()

    # Balance query flow
    if any(k in lower for k in ["how much", "kitna", "balance", "total due", "owe"]):
        names = extract_names(transcript)
        if names and names[0] in balances:
            person = names[0]
            due = round(balances[person], 2)
            return {
                "status": "query",
                "spoken_reply": f"{person} currently has a balance of {due:g} rupees.",
                "state": build_state(),
            }
        total = round(sum(v for v in balances.values() if v > 0), 2)
        return {
            "status": "query",
            "spoken_reply": f"Total receivable across your ledger is {total:g} rupees.",
            "state": build_state(),
        }

    # Instant voice correction flow
    if any(k in lower for k in ["change that to", "make that", "instead", "galat"]) and LEDGER_DB:
        new_amt = extract_amount(transcript)
        if new_amt:
            last_tx = LEDGER_DB[-1]
            last_tx.amount = new_amt
            last_tx.timestamp = datetime.now().strftime("Today, %I:%M %p")
            return {
                "status": "updated",
                "spoken_reply": f"Updated {last_tx.contact}'s latest entry to {new_amt:g} rupees.",
                "state": build_state(),
            }

    amount = extract_amount(transcript)
    names = extract_names(transcript)
    if not amount or not names:
        return {
            "status": "clarify",
            "spoken_reply": "I caught part of that—please include a name and rupee amount.",
            "state": build_state(),
        }

    items = extract_items(transcript)
    now_label = datetime.now().strftime("Today, %I:%M %p")

    # Split expense flow
    if any(k in lower for k in ["split", "equally", "pannanum", "baant"]):
        include_self = any(k in lower for k in ["me", "my", "naan", "mujhe"])
        divisor = len(names) + (1 if include_self else 0)
        share = round(amount / max(divisor, 1), 2)
        for person in names:
            LEDGER_DB.append(
                Transaction(
                    id=str(uuid.uuid4())[:8],
                    contact=person,
                    items=f"{items} Split (1/{divisor} of ₹{amount:g})",
                    amount=share,
                    tx_type="SPLIT_EXPENSE",
                    raw_transcript=transcript,
                    timestamp=now_label,
                )
            )
        return {
            "status": "logged",
            "spoken_reply": f"Split {amount:g} rupees into {divisor} shares—{share:g} rupees each for {' and '.join(names)}.",
            "state": build_state(),
        }

    # Payment received vs credit given flow
    is_payment = any(k in lower for k in ["received", "got", "jama", "returned", "paid back", "vasool", "deduct", "cut off", "minus"]) or (
        re.search(r"\bfrom\b", lower) is not None and not any(k in lower for k in ["credit", "udhar", "likh"])
    )
    tx_type = "PAYMENT_RECEIVED" if is_payment else "CREDIT_GIVEN"
    person = names[0]

    LEDGER_DB.append(
        Transaction(
            id=str(uuid.uuid4())[:8],
            contact=person,
            items=items,
            amount=amount,
            tx_type=tx_type,
            raw_transcript=transcript,
            timestamp=now_label,
        )
    )
    updated_bal = round(compute_balances().get(person, 0.0), 2)
    mode_phrase = "payment received from" if is_payment else "credit for"
    return {
        "status": "logged",
        "spoken_reply": f"Logged {amount:g} rupees {mode_phrase} {person}. Balance is now {updated_bal:g} rupees.",
        "state": build_state(),
    }


@app.post("/api/undo")
def undo_last():
    if not LEDGER_DB:
        return {"status": "empty", "spoken_reply": "No entries left to undo.", "state": build_state()}
    removed = LEDGER_DB.pop()
    return {
        "status": "undone",
        "spoken_reply": f"Undid {removed.amount:g} rupees entry for {removed.contact}.",
        "state": build_state(),
    }


@app.get("/", response_class=HTMLResponse)
def home():
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BolKhata — Voice-First Khata & Splitter</title>
  <style>
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --ink: #0f172a;
      --muted: #64748b;
      --accent: #1d4ed8;
      --green: #15803d;
      --red: #b91c1c;
      --border: #e2e8f0;
    }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--ink); display: flex; justify-content: center; }
    .shell { width: 100%; max-width: 480px; min-height: 100vh; background: var(--surface); padding: 18px 18px 108px; }
    .top { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 14px; }
    .top h1 { margin: 0; font-size: 1.35rem; }
    .top small { color: var(--muted); }
    .pill { background: #eff6ff; color: var(--accent); font-size: 0.72rem; font-weight: 600; padding: 5px 10px; border-radius: 999px; }
    .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }
    .card { border: 1px solid var(--border); border-radius: 12px; padding: 12px; }
    .card small { color: var(--muted); font-size: 0.76rem; display: block; }
    .card strong { font-size: 1.3rem; }
    .pos { color: var(--green); }
    .neg { color: var(--red); }
    .voice-box { background: #f1f5f9; border-left: 4px solid var(--accent); border-radius: 10px; padding: 12px; margin-bottom: 14px; }
    .voice-meta { display: flex; justify-content: space-between; align-items: center; margin-top: 8px; gap: 8px; font-size: 0.76rem; color: var(--muted); }
    .btn { background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 5px 10px; font-size: 0.78rem; font-weight: 600; cursor: pointer; }
    .label { font-size: 0.75rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin: 14px 0 8px; }
    .samples { display: flex; flex-wrap: wrap; gap: 6px; }
    .sample { background: #fff; border: 1px solid #cbd5e1; border-radius: 999px; padding: 6px 10px; font-size: 0.76rem; cursor: pointer; }
    .sample:hover { border-color: var(--accent); color: var(--accent); }
    .balances { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 6px; }
    .bal-card { min-width: 106px; border: 1px solid var(--border); border-radius: 10px; padding: 9px 11px; }
    .row { display: flex; justify-content: space-between; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid #f1f5f9; gap: 10px; }
    .row small { color: var(--muted); font-size: 0.74rem; display: block; margin-top: 2px; }
    .dock { position: fixed; bottom: 0; width: 100%; max-width: 480px; background: rgba(255,255,255,0.96); border-top: 1px solid var(--border); padding: 12px 16px; display: flex; gap: 8px; align-items: center; }
    .mic { background: var(--accent); color: #fff; border: none; border-radius: 999px; padding: 12px 16px; font-weight: 700; cursor: pointer; }
    .mic.active { background: var(--red); }
    .inp { flex: 1; border: 1px solid #cbd5e1; border-radius: 999px; padding: 10px 14px; font-size: 0.88rem; }
  </style>
</head>
<body>
  <div class="shell">
    <div class="top">
      <div>
        <h1>BolKhata</h1>
        <small>Voice-First Khata & Expense Splitter</small>
      </div>
      <span class="pill" id="statusPill">Ready</span>
    </div>

    <div class="grid2">
      <div class="card">
        <small>To Receive</small>
        <strong class="pos" id="toReceive">₹0</strong>
      </div>
      <div class="card">
        <small>To Pay / Settled</small>
        <strong class="neg" id="toPay">₹0</strong>
      </div>
    </div>

    <div class="voice-box">
      <div id="spokenText">Tap <strong>Speak</strong> or pick a voice phrase below to test end-to-end logging.</div>
      <div class="voice-meta">
        <span id="heardLine">Supports English, Hinglish, Tanglish & Tenglish</span>
        <button class="btn" onclick="undoEntry()">Undo</button>
      </div>
    </div>

    <div class="label">Quick Voice Commands</div>
    <div class="samples">
      <button class="sample" onclick="runVoice('Suresh ke account mein 220 rupees milk likh do')">Hinglish Credit (₹220)</button>
      <button class="sample" onclick="runVoice('Priya, Deepa, and naan 600 lunch split pannanum')">Tanglish Split (₹600)</button>
      <button class="sample" onclick="runVoice('Received 150 from Ramesh')">Payment Received (₹150)</button>
      <button class="sample" onclick="runVoice('Ramesh ka total kitna hua?')">Balance Query</button>
      <button class="sample" onclick="runVoice('Make that 180 instead')">Voice Edit</button>
    </div>

    <div class="label">Balances</div>
    <div class="balances" id="balances"></div>

    <div class="label">Recent Entries</div>
    <div id="entries"></div>
  </div>

  <div class="dock">
    <button class="mic" id="micButton" onclick="startListening()">🎙 Speak</button>
    <input class="inp" id="manualBox" placeholder="Type/paste voice transcript & press Enter..." onkeydown="if(event.key==='Enter') sendManual()" />
  </div>

  <script>
    function speak(msg) {
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(msg);
        utterance.lang = "en-IN";
        window.speechSynthesis.speak(utterance);
      }
    }

    function render(state) {
      document.getElementById("toReceive").textContent = "₹" + state.to_receive;
      document.getElementById("toPay").textContent = "₹" + state.to_pay;
      document.getElementById("statusPill").textContent = state.ai_status.includes("key not set") ? "No-Key Voice Mode" : "API Key Mode";

      document.getElementById("balances").innerHTML = Object.entries(state.balances)
        .map(([name, bal]) => `
          <div class="bal-card">
            <div style="font-weight:700;font-size:0.88rem">${name}</div>
            <div class="${bal >= 0 ? "pos" : "neg"}" style="font-weight:700;margin-top:3px">₹${bal}</div>
          </div>
        `).join("");

      document.getElementById("entries").innerHTML = state.transactions
        .map(tx => `
          <div class="row">
            <div>
              <strong>${tx.contact}</strong> · <span style="font-size:0.82rem">${tx.items}</span>
              <small>"${tx.raw_transcript}" · ${tx.timestamp}</small>
            </div>
            <strong class="${tx.tx_type === "PAYMENT_RECEIVED" ? "neg" : "pos"}">
              ${tx.tx_type === "PAYMENT_RECEIVED" ? "-" : "+"}₹${tx.amount}
            </strong>
          </div>
        `).join("");
    }

    async function refreshState() {
      const res = await fetch("/api/state");
      render(await res.json());
    }

    async function runVoice(transcript, confidence = 0.95) {
      document.getElementById("heardLine").textContent = 'Heard: "' + transcript + '"';
      const res = await fetch("/api/voice", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transcript, confidence })
      });
      const data = await res.json();
      document.getElementById("spokenText").textContent = data.spoken_reply;
      speak(data.spoken_reply);
      if (data.state) render(data.state);
    }

    async function undoEntry() {
      const res = await fetch("/api/undo", { method: "POST" });
      const data = await res.json();
      document.getElementById("spokenText").textContent = data.spoken_reply;
      speak(data.spoken_reply);
      if (data.state) render(data.state);
    }

    function sendManual() {
      const box = document.getElementById("manualBox");
      if (!box.value.trim()) return;
      runVoice(box.value.trim(), 0.98);
      box.value = "";
    }

    let activeRec = null;
    function startListening() {
      const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Rec) {
        document.getElementById("spokenText").textContent = "SpeechRecognition not supported in this browser—use the quick chips or text box.";
        return;
      }
      if (activeRec) {
        activeRec.stop();
        return;
      }
      const rec = new Rec();
      activeRec = rec;
      let finalTranscript = "";
      let latestTranscript = "";
      let latestConf = 0.9;
      let silenceTimer = null;
      let submitted = false;
      const isMobile = /Android|iPhone|iPad/i.test(navigator.userAgent);

      rec.lang = "en-IN";
      rec.continuous = !isMobile;
      rec.interimResults = true;
      rec.maxAlternatives = 1;

      const btn = document.getElementById("micButton");
      btn.classList.add("active");
      btn.textContent = "Listening... (Tap to stop)";
      document.getElementById("heardLine").textContent = "Listening... speak your full sentence";

      function submitTranscript() {
        if (submitted) return;
        submitted = true;
        if (silenceTimer) clearTimeout(silenceTimer);
        if (latestTranscript.trim()) {
          runVoice(latestTranscript.trim(), latestConf);
        } else {
          document.getElementById("spokenText").textContent = "Didn't catch any speech—please try again or use a quick chip.";
        }
      }

      rec.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const piece = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalTranscript += piece + " ";
          } else {
            interim = piece;
          }
          if (event.results[i][0].confidence) {
            latestConf = event.results[i][0].confidence;
          }
        }
        latestTranscript = (finalTranscript + interim).trim();
        document.getElementById("heardLine").textContent = 'Hearing: "' + latestTranscript + '"';
        if (!isMobile) {
          if (silenceTimer) clearTimeout(silenceTimer);
          silenceTimer = setTimeout(() => {
            rec.stop();
          }, 1200);
        }
      };
      rec.onerror = () => {
        if (silenceTimer) clearTimeout(silenceTimer);
        document.getElementById("spokenText").textContent = "Mic capture failed—allow mic access or use a quick chip.";
      };
      rec.onend = () => {
        activeRec = null;
        btn.classList.remove("active");
        btn.textContent = "🎙 Speak";
        submitTranscript();
      };
      rec.start();
    }

    refreshState();
  </script>
</body>
</html>
"""

