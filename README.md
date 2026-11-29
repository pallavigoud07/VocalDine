# 🎙️ VocalDine — Speak. Connect. Dine.

A voice-first, multilingual restaurant ordering prototype built for the **Wispr x Scaler Hackathon (Round 2)**.
Customers speak their order in English, Telugu or Hindi (plus 20 more Indian languages for speech capture); the kitchen receives it live.

## Problem
Restaurant menus and ordering apps assume typing, reading and navigating — a barrier for elderly diners, people with low literacy in English, and anyone whose first language is not English.

## Solution
Tap the mic, say *"I want two masala dosas and one cold coffee"* (or the Telugu / Hindi equivalent). VocalDine recognises the sentence, matches menu items and quantities locally, adds them to the cart, replies in the same language (text + speech), and only saves the order after the customer confirms. The kitchen dashboard shows it instantly and staff move it through Pending → Preparing → Ready → Completed.

## Features
- Language selector: English, Telugu, Hindi up front, 20 more Indian languages under "More languages"
- Voice ordering with start/stop, listening animation, live transcript, error messages and **Retry**
- Typed-order fallback (works in any browser)
- Local rule-based parser: per-language keyword dictionaries, number words + digits, multiple items per sentence, customizations (extra/less spicy, no sugar, no ice)
- Uncertain input → asks the user to repeat; nothing is ever auto-submitted
- Editable cart, clear cart, review modal with Confirm / Cancel
- Spoken replies via browser Speech Synthesis (graceful text-only fallback if no voice is installed)
- Kitchen dashboard (`/kitchen`): live polling every 4 s, status buttons, status filters, counters
- SQLite persistence (orders, order items, quantity, price, status, created time); prices are computed **server-side**

> **Honesty note:** there is no AI/LLM. Understanding is done by dictionary + rule matching in `app.py`. Responses come from predefined templates.

## Telugu / Hindi voice output (important)
Browsers can only *speak* a language if a voice for it is installed on the device. Hindi usually exists; **Telugu often does not** (desktop Chrome's built-in Google voices don't include it).
- **Windows:** Settings → Time & language → Language & region → add Telugu (or Hindi) → Speech. **Android:** Google Text-to-speech has te-IN / hi-IN. **macOS/iOS:** System Settings → Accessibility → Spoken content → System voice → manage voices.
- **No voice installed?** Tick *Use online voice* on either page. It uses Google Translate's unofficial TTS URL (free, no API key, needs internet, sends the spoken sentence to Google, and may stop working at any time). If that is off or fails, the kitchen speaks in English instead of staying silent, and the customer page shows the reply as text.
- The kitchen page shows which voice is in use under the language selector.
Speech *recognition* (Chrome/Edge, internet required) is separate from voice output.

## Conversational assistant
The customer page is a chat. The assistant keeps context across turns and asks follow-up questions, e.g.:
> You: *two masala dosa with extra onions* → Bot: *Got it… Anything else, or shall I place the order?* → You: *make it three* → *one more cold coffee* → *that's all* → Bot reads the summary and total → *yes* → order placed.

It also handles: greetings, "show menu" / "drinks", "what do you recommend?" (offers a combo and waits for yes/no), "how much is idli?", "what is paneer butter masala?", "remove the coffee", "make it extra spicy", "note: no onions", "what's in my cart?", "cancel". Quick-reply chips follow each answer, and **hands-free mode** re-opens the mic after each spoken reply.
Implemented as a rule-based dialogue manager in `app.py` (`converse()`, endpoint `POST /api/chat`) with English/Telugu/Hindi templates. It is **not** a generative AI model: it understands the phrases and intents listed above, and says so when it doesn't understand. Quantity changes ("make it three") currently work in English/digits only. Nothing is saved until the customer says yes (or taps Confirm).

## Spoken customizations
After you add a dish the assistant asks, out loud, for special requests (e.g. "Any special requests for the Masala Dosa, like extra spicy, extra onions, extra chutney?"). Just answer by voice: "extra spicy", "no onions", "extra sugar", "less sugar", "no ice" (also in Telugu/Hindi, e.g. ఎక్కువ కారం, ज्यादा चीनी). It applies to the dish you just discussed. Requests the dish doesn't list (e.g. "extra cheese" on a dosa) are passed to the kitchen as special instructions. The cart chips are an optional manual fallback.

## Customizations, dish questions & voice commands
- **Customizations by voice or chips:** "two masala dosa with extra onions", "paneer with extra cheese", "cold coffee no sugar" (English, Telugu, Hindi keywords). Unknown English extras like "no mushrooms" are saved as free-text notes. Anything the dish doesn't offer goes into the special-instructions box.
- **Ask about a dish:** "What is paneer butter masala?", "మసాలా దోస అంటే ఏమిటి", "पनीर बटर मसाला क्या है" — the app answers with description, spice level and price (text + speech) and does not add anything to the cart. Each menu card also has an **About this dish** button.
- **Kitchen voice (English / हिन्दी / తెలుగు):** the language selector on `/kitchen` controls both what is spoken (new-order announcements with localized dish names, customizations, instructions, total; status confirmations) and the voice commands: "order 5 preparing / ready / completed", "read order 5", "read pending orders" — Telugu e.g. "ఆర్డర్ 5 రెడీ", "ఆర్డర్ 5 పూర్తి"; Hindi e.g. "ऑर्डर 5 तैयार", "ऑर्डर 5 पूरा". Order numbers can be digits or number words up to twenty.

## Voice confirmation & kitchen alerts
- After understanding an order, the app **speaks the summary, then listens for "yes" / "no"** (English, Telugu, Hindi words). "Yes" places the order; "no" clears the cart. Buttons always work too.
- Each cart line has customization chips (extra spicy, less spicy, no sugar, no ice) and the cart has a **special instructions** box. Both are saved and shown on the kitchen dashboard.
- Kitchen dashboard: click **Enable voice alerts** once (browsers block audio until a click). New orders then trigger a beep and a spoken announcement with items, customizations, instructions and total. Each order has a **Read aloud** button.

## Tech stack
HTML/CSS/JavaScript · Python Flask · SQLite · Web Speech API (recognition) · Speech Synthesis API (voice output) · Docker / Docker Compose. No API keys, no paid services.

## Run with Docker
```bash
docker compose up --build
```
press v then press enter.
Open http://localhost:5000 (customer) and http://localhost:5000/kitchen (kitchen). Data persists in a Docker volume.

## Run locally
```bash
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

## How to test voice ordering
1. Open the customer page in **Chrome or Edge** (allow microphone access). Open `/kitchen` in a second tab.
2. Pick a language and tap the mic. Try:
   - EN: "I want two masala dosas and one cold coffee."
   - TE: "నాకు రెండు మసాలా దోసలు మరియు ఒక కోల్డ్ కాఫీ కావాలి."
   - HI: "मुझे दो मसाला डोसा और एक कोल्ड कॉफी चाहिए।"
3. Check the cart → **Review & Confirm** → **Confirm Order**.
4. In the kitchen tab, press *Mark as Preparing → Ready → Completed*.

No mic? Use the typed box, e.g. `3 idli, a plain dosa and mango juice with no sugar`.

## Limitations
- `SpeechRecognition` is only reliable in Chromium browsers (Chrome/Edge, Android Chrome); Firefox lacks it, Safari is partial. Chrome streams audio to Google's servers, so **internet is required** for recognition.
- Recognition quality varies by language; some of the 20 extra languages (e.g. Bodo, Santali, Dogri, Maithili, Kashmiri) are likely **unsupported** by the browser — the app shows a clear error and offers typing.
- Spoken replies need an installed voice for that language; otherwise the reply is shown as text only.
- Item dictionaries and reply templates exist for English, Telugu and Hindi only. Other languages recognise digits and English item names and reply in English.
- Dish images are illustrated artwork generated by `gen_images.py` (always available, works offline). For real photos: run `python fetch_images.py` (best effort, needs internet) or add your own `static/images/<dish_name>.jpg`, which overrides the illustration. Older note: dish photos load from `static/images/<dish_name>.jpg` first, then Wikimedia Commons (internet needed), then an emoji tile if neither works. Run `python fetch_images.py` once (with internet) to download them locally, or drop your own photos in `static/images/` (e.g. `masala_dosa.jpg`, `cold_coffee.jpg`). Some Commons file names are best guesses and may not exist, so check the cards and add your own photo if one falls back to an emoji.
- No authentication — prototype only.

## Screenshots
Add images to a `screenshots/` folder and link them here:
- `screenshots/customer.png` · `screenshots/voice.png` · `screenshots/confirm.png` · `screenshots/kitchen.png`

## Project structure
```
app.py            Flask API, SQLite, parser, language templates
templates/        index.html (customer), kitchen.html
static/           style.css, app.js
Dockerfile · docker-compose.yml · requirements.txt
```
