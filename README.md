# NutriTrack Studio 8.0

Plan the next meal from what you’ve already eaten, what’s in your fridge and what you want to spend. NutriTrack combines a food diary, meal planner and nutrition assistant. Python and SQLite run on your computer.

![NutriTrack welcome page with a sample meal](docs/images/login.png)

**Already connected to Git?** Stop Studio with Ctrl+C, double-click **Update-NutriTrack.bat**, then **Start-NutriTrack.bat**. Keep your current folder. The first launch after this update may need internet for Python dependencies.

**New here?** Clone the repository, start **Start-Lite.bat** on Windows and choose **Explore demo**. No API keys are required. For local image recognition or semantic search use **Start-NutriTrack.bat**. [More setup options](#run-on-windows) · [Verification](docs/VERIFICATION.md) · [Model results](docs/INDIAN-DISHES.md)

~~~sh
git clone https://github.com/jebrannnnn12413/NutriTrack.git
cd NutriTrack
~~~

## A day with Companion

1. In Overview, type “2 rotis and a katori dal”. Check the weights and confirm. To edit an existing meal, try “Change yesterday’s lunch to 3 rotis”. Select the original item and review the change.
2. Open **Companion → Plan my meals**. Set a daily rupee limit, choose one, three or seven days and prioritise protein, calories or cost. The preview uses logged food, existing bookings, your diet, saved exclusions, familiar meals and known prices. Swap options and select the meals to schedule. Empty slots can mean there is no suitable match. Missing prices make the total incomplete.
3. Cooking at home? Use **Fridge to recipe** and confirm each ingredient. Eating out? Choose **Read a menu**, paste a menu or scan an English photo and adjust dishes, prices and portions. Protein per rupee uses your food library and the price you confirm. Restaurant preparation can differ.
4. Open **Eating patterns** after 14 logged days. The app groups similar days, highlights unusual totals and compares predictions against later observations. **Diary calendar** opens the entries behind a date. **Movement & sleep** accepts manual entries or a CSV with the header `date,steps,minutes,sleep` and dates in YYYY-MM-DD format. Sleep is in hours. Activity does not change calorie goals.
5. Press **Ctrl+K** to find a tool. Choose **Personalise** for colours and Overview widgets. **System checks** tests the database, lists optional packages, checks for app updates and can send a sample chat request to Gemini.

[Daily companion](docs/images/companion.png) · [Overview](docs/images/dashboard.png) · [Mobile companion](docs/images/companion-mobile.png) · [Three-day meal preview](docs/images/menu-preview.png)

## Git setup and updates

Keep a single checkout for daily use. The updater fetches main, checks for local code edits, backs up an existing SQLite database when an update is available and only applies a fast-forward. It refuses to overwrite ignored files. The optional daily check in System checks contacts GitHub to compare revisions. You control when to install an update.

The local .env, diary, backups, virtual environments and downloaded model caches are ignored. Keep personal exports and credentials outside tracked folders. Never force-add private files or put credentials in a Git URL. Keep an independent backup before changing computers.

## More things to try

1. Type **Aaj maine 2 roti, ek katori dal aur chai pi** into Overview. For voice entry select the microphone, choose English / Hinglish or Hindi, start listening and check the transcript. Speech recognition may use your browser provider's servers. You can always type.
2. Review the foods, date and grams. Try **Correct with words** with “actually 3 roti”. Select the portion checkbox to save grams per unit. Confirm to write the meal. Try **Repeat yesterday’s lunch** after logging a lunch the previous day. The parser recognises common names and units and may omit unfamiliar words. Add missing foods or remove unwanted matches.
3. Choose the camera for a mixed plate. Pick Local, Gemini or manual. For one supported dish choose **Indian dishes · single food**. This local classifier can abstain and needs the full install. See the [15 labels and evaluation](docs/INDIAN-DISHES.md). The local scanner ranks nine overlapping image crops. Its boxes are approximate. Gemini receives the photo only when selected. Draw missing boxes and remove errors. Pick each recognised food and type measured weights. Enabling feedback stores label pairs and counts in this account. Two matching reviews prioritise a suggestion without retraining a model. Photos are excluded from the feedback export.
4. Try **Remember I like paneer**, **Plan dinner tomorrow**, **Show my shopping list**, **Create a recipe** or **Explain my charts**. The assistant opens the relevant tool. Check and save changes yourself. Preferences and optional portions persist per account. They can be cleared in Assistant memory. Cloud explanations can include relevant preferences such as your routine. Keyword filters cannot establish allergy safety.
5. Open **Insights lab** for month-to-date results, a 13-week diary heatmap, a 14-day protein chart, meal timing and target coverage. Select a date to see that period. Use **Monthly report** and print to PDF. Food cost uses current example prices or saved overrides. Price and mineral records use exact food names. Only supplied iron and calcium values count. Check the recorded coverage.
6. Choose **Compare foods** to compare three items per 100 g, typical serving or equal calories. Alternatives come from eligible pantry items. Similarity uses absolute differences in protein, carbs and fat per 100 g. The price and fibre filters also compare equal weights. Prices are editable.
7. In a personal account choose **Settings → Devices & offline**. On localhost or HTTPS, install from a supported browser. Enable the offline diary with a separate passphrase. The browser holds one encrypted account copy containing recent food entries, a saved-food list and pending meals. Keep one active tab. Reconnect to the same app address to sync. After a restart, sign in to the original account and unlock in Settings. If a food was removed, recreate its exact name before retrying. Clearing browser storage or losing your passphrase can lose unsynced entries. Reminders run while the app is open. The moon icon switches themes.

See [night mode](docs/images/night.png), [mobile](docs/images/nightMobile.png), [Insights lab](docs/images/lab.png) and a [sample monthly report](docs/Monthly-report.pdf).

## How weight trends work

A rolling 28-day line fit uses elapsed days and observed weights. The slope is reported per week with an approximate spread of two standard errors. The optional next-week projection also includes residual variation. These are descriptive estimates with assumptions about steady trends and independent errors. Real records can violate those assumptions. No target changes automatically.

Studio requires an adult profile, at least 24 food days and eight weigh-ins including both ends of the period. It excludes sample meals. A stable window uses average logged intake as a rough maintenance proxy. Large weight changes, large intake fluctuations and sparse data suppress the estimate. Incomplete logging can still distort it. Same-day calorie and weight correlation needs at least seven paired days with variation and cannot show causation.

## Find a feature

| Start here | What happens |
| --- | --- |
| Overview → Scan food → Barcode | Take or upload an EAN-8, EAN-13 or UPC-A photo, or type the code. The app checks your saved products first. Choose **Look up online** to send the code to Open Food Facts. Review results before saving. |
| Scan food → Label | Take a photo of a cropped English nutrition panel or paste text. Correct the text, select the column and specify its weight. For 30 g per serving, enter 30. Review the calculated values per 100 g. Blank fields need manual input. |
| Food library → Scan package | Search or create a product. From a new barcode, select **Scan nutrition panel** to save a label under that code. Search the library later by name or barcode. |
| Recipes → Meal ideas | Pick available foods and adjust the example prices per 100 g. Set your calorie target, budget in rupees and preference. Check **Use Gemini for recipe ideas** to request a suggested name and method. Review a result, edit the notes and save the recipe. |
| Progress → Weekly insights | View the facts behind your local review. With a configured key and three or more days of food records, choose **Ask Gemini** to request a personalised recap. |
| Floating chat button | Select Local or Gemini. Deep search is a separate retrieval setting. The badge on each answer tells you which provider produced it. |

Camera access needs permission in a supported browser on localhost or HTTPS. You can always upload a photo. Use well-lit, straight images. The OCR model reads English and can miss decimals, units or columns. The app expects grams, so do not enter millilitres as grams. Raw and prepared weights differ. Diet tags and ingredient names cannot establish allergy safety.

Meal matching uses a limited set of two- and three-ingredient combinations. It filters by dietary tags, caps estimated ingredient cost at your budget, and accepts meals within 20% of the target. Prices are editable examples for one search. Actual purchase costs depend on package sizes, preparation and local prices. Additional seasonings, oils or substitutions will change the totals.

The [Studio 7 technical report](docs/NutriTrack_7.0_Technical_Report.pdf) covers the previous release. See the [API guide](docs/API.md) for current endpoints.

## Run on Windows

1. Open the cloned repository. If you downloaded a ZIP instead, extract the whole archive to a writable folder. Git updates require a connected checkout.
2. Open NutriTrack and double-click **Start-NutriTrack.bat**. Keep the terminal open. Setup installs Python packages into a project environment on the first run. The app opens at [127.0.0.1 on port 8501](http://127.0.0.1:8501). Stop it with Ctrl+C.
3. On the welcome page, try the sample meal arrows and change the portion under **How it works**. Select **Explore demo** for the full sample dashboard. Use **Create an account** for your own diary or **Sign in** to return. The demo is a separate temporary account. Sign out to delete it and its records.
4. Run the full launcher and try a scan and Deep search while online. The first use fetches pretrained model files, roughly 560 MiB combined, in addition to the Python packages. Subsequent runs reuse the cache. The small Indian classification head is included. The pretrained model files download separately.

**Need a quick start?** Double-click **Start-Lite.bat** to skip installing optional vision and semantic-search packages. Lite includes manual plate editing, voice and text entry, the diary, 7,785 offline USDA records, chat and forecasting. Use the full launcher later in the same folder.

**If Windows reports “No suitable Python runtime found”** the launcher checks several installed 64-bit CPython versions from 3.10 through 3.14, including the python command. For best compatibility with model packages, use 64-bit Python 3.12. If missing, run the following in PowerShell, then reopen the launcher.

```powershell
winget install --exact --id Python.Python.3.12 --architecture x64
```

If setup fails on optional packages the full launcher tries the core tracker. If the browser does not open, use the address printed in the terminal. If an old instance is using the port, close it before starting this one.

## Moving a diary to a fresh installation

Close both versions. Back up the previous data/nutritrack.db. Before starting this fresh copy, copy the backed-up database into its data folder. If a new database already exists, preserve it separately first. Studio adds missing database tables at startup. It keeps diary and recipe records. Copy your old .env file beside studio.py to keep your local API settings. Avoid copying old virtual environments. CSV exports are available in Profile & settings under Data & sample meals. Protect the database as personal information.

## Backup and recovery

On Windows run **Backup-NutriTrack.bat** after setup. To restore, close the server, drag a trusted .db backup onto **Restore-NutriTrack.bat** and review the confirmation. The restore checks the input and saves the existing database before replacement. All accounts are included in a backup. Keep that unencrypted file private. The browser offline copy and .env are separate.

From a terminal use `python scripts/diary_backup.py` and `python scripts/diary_backup.py --restore path/to/backup.db`. Output goes to the backups directory beside the database. Keep the previous folder until you have checked the new diary.

### Optional encrypted snapshots

Run `python -m scripts.protected_backup --new-key` once in the project environment and store the result in a password manager. Set NT_BACKUP_KEY to that value and NT_BACKUP_DIR to a private absolute folder path in your local .env. Restart Studio. While running, it checks hourly and writes one encrypted snapshot per calendar day. If the folder is synced, only place encrypted copies there. Keep the key separate. Review the console for failures and manage retention yourself.

To recover, use `python -m scripts.protected_backup --decrypt path/to/snapshot.ntbackup --out restored.db` with the matching key configured. Treat restored.db as private. Stop Studio and use the normal restore process described above. A password reset cannot recover a lost backup key.

Under **Settings → Account recovery**, generate a one-time code and store it privately before you need it. Choose **Use a recovery code** on the sign-in screen. Resetting the password invalidates previous sessions and the code. Generate a new one after signing back in.

## Run from VS Code

From the NutriTrack directory in a Windows terminal with Python available, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-full.txt
.\.venv\Scripts\python.exe studio.py
```

Use requirements.txt for the lighter install. On Linux or macOS use python3 and .venv/bin/python. Studio starts from **studio.py**. The separate legacy interface is retired. Use studio.py for this release.

## Diary and planning

1. In **Food diary**, use the bookmark next to a meal to save its ingredients as a recipe. You can also start in **Recipes**. Enter grams for one serving and check the calculated nutrients. Use Food library to add a missing ingredient. Pictures are illustrative.
2. Choose **Plan**, pick a meal and date, and try 1.5 servings. **Meal planner** displays seven days at a time. **Shopping list** combines amounts by food name for that window. Tick purchased items and select **Save list** to keep a text copy. Ticks reset when you close the list. These are recipe weights, including cooked quantities.
3. Select **Log meal** when you eat a planned meal. It moves into your diary once and drops off your shopping list. Future meals stay in the plan. To skip planning, use **Log serving** in Recipes.
4. On **Overview**, tap +250 ml or +500 ml to log water. Use the sliders to edit the amount or set a personal goal. The initial goal is an editable example. A streak counts consecutive days with a food entry through today.
5. Under **Progress**, record weight, compare the last seven days to the previous seven and print a report. Use the browser’s Save as PDF option for a file. Pick an end date for a different week. Missing days are excluded from averages. Weight history uses records in the last 30 days and stays separate from your profile.
6. Preview the [recipe collection](docs/images/recipes.png), [meal planner](docs/images/planner.png), [progress screen](docs/images/progress.png) and [sample weekly report](docs/Weekly-report.pdf).

## Assistant, photo recognition and forecasting

- Select the chat icon in the bottom-right corner. Ask “How much protein have I had today?” and then “What about carbs?” Try “Calories in 200g cooked quinoa?” and open the source.
- For a search by meaning, enable Deep search and ask “Which foods are rich in iron?” It uses MiniLM and FAISS or NumPy alongside keyword matching. The default local assistant calculates answers and retrieves explanatory passages. Gemini is optional for generated explanations.
- Open Food library → Search USDA and try “quinoa cooked”. Confirm the preparation and dietary category before importing.
- Choose Scan food → Meal and upload a single dish. Check the suggestion and enter the actual portion in grams. The image alone cannot establish ingredients, oil or portion size. Mixed plates and uncertain results can require manual entry.
- In Analytics → ML forecast, select Include demo meals to illustrate a forecast. The model needs at least 28 logged days. Demo data is excluded by default. Illustrative scores do not establish real-world accuracy.

## Settings and privacy

No API keys are needed for the local demo. For optional online tools, copy .env.example to .env beside studio.py and set your own GEMINI_API_KEY and/or USDA_API_KEY. Use GEMINI_MODEL to select a supported model on your account. Restart the app. Never share .env, your keys, or your database. Test Gemini from Settings → Assistant connection. Select **Use Gemini in chat** or choose **Gemini** in the floating assistant. Studio remembers your selection for this account in this browser, including after sign-out. Choose Local to switch back. Look for the provider and model on each answer. See [assistant troubleshooting](docs/Gemini.txt).

Label OCR runs in your browser using bundled Tesseract.js files. Extracted text goes to the local Python server for conversion. Barcode and meal photos are processed in memory by the local server. Open Food Facts requests send a barcode only after you choose online lookup. Product information comes from [Open Food Facts](https://world.openfoodfacts.org/) under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Results can be incomplete or out of date.

Gemini recipe generation shares the shortlisted ingredients, quantities, costs, nutrient totals, preference and limits. Weekly generation sends aggregate observations, excluding names, weight records and individual meals. The chat setting is independent of these choices. Generated descriptions may contain mistakes. Check them against your selected foods.

Local search and chat work without sending questions to an external provider. If you enable Gemini, the question, recent messages and relevant facts or passages may be sent to Google. Online USDA search sends the search text to USDA. Sign out on shared computers. Demo accounts left open during a restart can remain in the database. The local SQLite file is unencrypted.

## Data and credit

- 39 original foods plus 12 regional recipe estimates seed a new account. Edit the values for your preparation. Recipes and food labels vary. The separate offline catalogue contains 7,785 records with energy and macronutrients from [USDA FoodData Central SR Legacy, April 2018](https://fdc.nal.usda.gov/download-datasets/). Each entry has an FDC ID. Missing optional values remain unknown. This historical snapshot does not track current packaged products.
- To reproduce data/usda.csv, download the [SR Legacy CSV archive](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip) and run `python scripts/build_food_index.py path/to/archive.zip`.
- The 74 notes include the original handbook and new explanations and project guides. The records include their source or identify a local guide. These are educational tools. Ask a qualified professional about medical conditions or a prescribed diet.
- Pretrained models are [Food-101 ViT](https://huggingface.co/nateraw/vit-base-food101), [CLIP via Xenova ONNX](https://huggingface.co/Xenova/clip-vit-base-patch32) and [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). Food artwork is illustrative. Licences for locally bundled Fraunces, Lucide, Plus Jakarta Sans and Chart.js are in static/LICENSES.txt.

See the [API guide](docs/API.md), [verification](docs/VERIFICATION.md) for tests and [deployment](docs/DEPLOYMENT.md) for running locally or in Docker.
