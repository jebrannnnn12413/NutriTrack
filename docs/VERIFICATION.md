# Studio 8 verification

On Python 3.12 and Linux, all 240 tests passed. The tests use disposable accounts and databases. Run the commands below from the project root.

~~~sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python scripts/check_setup.py
python scripts/build_release.py
~~~

- Chromium at 1440 × 960 and 390 × 844 covered the Companion, three-day menu preview, a manual fridge selection, menu comparison, the calendar, pattern review, system checks, command search, editing a logged meal, changing themes and recording activity. A second mobile run scheduled meals, created a test account, unlocked an encrypted diary while offline and confirmed that a queued entry synced after reconnection.
- Tests cover occupied meal slots and rollback, price limits, preference filters, mismatched original diary entries, partial activity updates, cross-account isolation, one-time recovery, revoked sessions, backup recovery with the correct key and rejection of incorrect keys. They also cover low-margin classifier scores and explicit cloud selection for fridge photos.
- See [Indian dish evaluation](INDIAN-DISHES.md) for the sample, performance and limitations. The stored coefficients reproduced the reported scores. A separate single-photo check passed through image decoding, the frozen ViT and the new classifier. The existing CLIP model was not re-evaluated in this release.
- The Gemini tests use substitutes and a missing-credential case. The end-to-end sample request in Companion lets an owner check the deployed key without sharing a personal diary.

## Earlier Studio 7 verification

The automated suite passed 228 tests. Ruff found no outstanding issues. To repeat the tests in a project environment, run

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python scripts/check_setup.py
```

- Studio 7 was checked in Chromium at 1440 × 960 and 390 × 844. The test covered correction of a mixed Hinglish meal, a simulated Hindi speech event, preferences, plan and recipe forms, shopping list, chart explanations, comparison and swapping, theme changes, drawing a plate region, offline reload, unlock and reconnection. A queued meal appeared in the diary after reconnecting. A sample monthly report printed to one A4 page.
- An upgrade trial used a separate Studio 5 database with 453 sample entries, six recipes, six plans and 20 wellness records. The counts survived migration to version 2 of the database schema and restoration of the original backup.
- The local CLIP crop scan identified salmon on an illustration and made other incorrect guesses. This is an exploratory check only. Automated Gemini plate tests used a substitute response to check box validation and correction ranking. Neither model has a measured mixed-plate accuracy here.
- The test suite includes review-only parsing, duplicate submissions, rollback, account boundaries, preferences, weight gates, price coverage, model jobs and backup checks. The microphone event used a supplied transcript. Real speech recognition was not tested.

## Earlier checks on the inherited Studio 5 modules

- Browser checks used Chromium at 1440 × 960 and 390 × 844. A generated EAN-13 image was read locally. A synthetic nutrition panel was read by the bundled OCR worker. The review form showed 360 kcal, 12 g protein, 60 g carbohydrate, 8 g fat and 120 mg sodium. Saving under the barcode allowed a repeat lookup and diary entry.
- The meal builder returned priced options, supported a restricted pantry and opened the recipe editor. A saved meal appeared under Recipes. The weekly insights card and a single-page A4 printout were checked.
- Automated tests cover per-serving conversions, invalid checksums, duplicate codes, account separation, dietary exclusions, price caps, missing days, model output validation, the offline fallback, recipe upgrades and API access checks.
- Browser checks used a simulated camera and test responses to verify product review, saving generated recipe notes and weekly generation. Gemini tests use simulated responses and errors. Open Food Facts tests use fixtures. A live Open Food Facts lookup timed out from the test environment. These tests do not establish recognition accuracy across physical packages.

## Earlier integration checks retained from Studio 3

- Chromium at 1440 × 950 and 390 × 844 showed the new interface. Demonstrated demo sign-in, chat, diary, analytics, forecast with sample meals, suggestions, library, settings and logout.
- The demo changed from 1,314 to 1,565 kcal after adding 85 g of paneer. The calculation stores decimal values before display rounding.
- Offline USDA lookup imported cooked quinoa. Chat showed 240 kcal for 200 g using FDC 168917.
- Local keyword retrieval and real MiniLM with FAISS returned relevant notes for questions about iron, fibre, vegetarian protein and hostel meals. The iron question displayed the NIH source in the browser.
- A pizza photo produced model agreement. The browser required a food selection and left the portion blank. A dashboard screenshot returned no food suggestion. Separate trials on mixed dishes and food artwork included withheld and uncertain results. No controlled accuracy benchmark was run.

After installing the full requirements, optional checks are available with

```sh
python scripts/check_integrations.py --rag
python scripts/check_integrations.py --photo path/to/meal.jpg
```

The optional --usda and --gemini flags make live requests with your own keys. Keys are unnecessary for local retrieval or scanning.

## Remaining limits

The Windows batch launchers and Docker build were not executed here. The browser and Python tests ran on Linux with locally available dependencies and model files. No live Gemini request or new live USDA API request was verified for Studio. The legacy USDA snapshot is bundled. Cloud connectivity, platform-specific package availability and first-time model downloads still depend on your machine and network. Model suggestions and estimates have no clinical validation. A physical camera was not tested.
