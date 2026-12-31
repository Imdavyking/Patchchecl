# PackCheck
[![Test](https://github.com/Imdavyking/Patchchecl/actions/workflows/test.yml/badge.svg)](https://github.com/Imdavyking/Patchchecl/actions/workflows/test.yml)

**Live app:** https://patchchecl-casty.sprites.app

**Demo video:** [watch](demo/packcheck-demo.mp4)

Take one photo of a medicine pack and PackCheck compares it with the NAFDAC Greenbook.

**It never says a product is genuine.** A fake can copy a real name and number. Ask a pharmacist, use the scratch code if the pack has one, and report suspects to NAFDAC by SMS on 20543.

## How it works
1. An AI model (through OpenRouter) reads the name, NAFDAC number and maker.
2. The check runs automatically. The page shows what was read so you can correct it and check again.
3. Plain code, not AI, compares them with the register.
4. If that does not match, an agent searches the register again (product name, likely misread numbers), shows each search and picks a next step. It cannot change the verdict or write its own advice.

## Family medicine cabinet
Save medicines with a nickname and expiry month. Each visit rechecks them against the register and flags expired or soon-expiring ones, and you can ask the agent which to look at. A random private code opens your cabinet; only its hash is stored, in SQLite on the Sprite's disk. Photos are not saved. Saved details are sent to the AI model when you ask a question. It gives no dose or safety advice.

## Save to Box
With the sample family open, **Save sample report to Box** writes a report to a `PackCheck` folder through the Sprites Box connector (`BOX_GATEWAY`). The connector is the app owner's account, so visitors' own medicines are never sent there.

## Run
    OPENROUTER_API_KEY=... python3 app.py     # http://localhost:8080
    python3 -m unittest discover -s tests

Without a key, you can still type the details.

### On a Fly.io Sprite
Add a custom API connector with base `https://openrouter.ai/api/v1` and your key as a Bearer token, grant the Sprite access, then:

    OPENROUTER_GATEWAY="<gateway URL>" python3 app.py

## Demo video
The **Record demo video** workflow records the live app and saves [the video](demo/packcheck-demo.mp4). The photo step uses `demo/pack.jpg`, a labelled mock-up, not a real medicine.

## Limits
Drugs only. The Greenbook endpoint is public but undocumented and may change.

## Credits
The Greenbook request format was learned from [Abeg Verify](https://github.com/Omonire/abeg-verify).

## License
[MIT](LICENSE)
