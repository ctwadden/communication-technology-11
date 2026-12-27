# FramePlot for Blender (add-on v0.4)

The add-on links a FramePlot plan to Blender. You plan the script and shots in FramePlot, build the scene in Blender, design the set, and watch it all play as an animatic. Every file stays in one film folder.

**You need:** Blender 4.2 or newer, on a Mac or PC (Blender doesn't run on Chromebooks). Google Drive for desktop is the easiest way to keep the film folder in Drive.

## Install (once per computer)
1. Download `frameplot-0.4.4.zip`. Keep a copy in the film folder's `plugins` folder.
2. In Blender, go to **Edit › Preferences › Get Extensions**, open the **⌄** menu (top right), choose **Install from Disk…** and pick the zip.
3. In the 3D Viewport, press **N** and open the **FramePlot** tab.

Installing also adds:
- **File › New › FramePlot Film**: a template that starts empty (no cube, camera or light), in metres, 24 fps, 1920 × 1080, with tabs for **Set design**, **Characters**, **Modeling**, **Look and light** and **Animatic**.
- **Open in Blender** links. On Windows this is set up automatically for the signed-in user (no admin rights). The add-on is installed per Windows account, so each student account installs it once. On a Mac, open **Edit › Preferences › Add-ons › FramePlot** and click **Set up Open in Blender** (it adds a small *FramePlot Link* app to your Applications folder).

## Open in Blender (from FramePlot)
1. In FramePlot, open **Virtual production ▾** and click **Open in Blender**.
2. FramePlot downloads your project (keep it for Drive as usual) and asks the computer to open Blender. The first time, Chrome asks whether to open the link. Tick **Always allow**.
3. Blender opens the **FramePlot Film** template, makes the film's folder (Google Drive › My Drive › FramePlot › *film title* if Google Drive for desktop is installed, otherwise Documents › FramePlot), saves the plan into it, builds the scene and saves *film title*.blend.
4. The next time, it opens that same .blend and rebuilds only the FramePlot part. Your set models and characters are kept.

The plan travels inside the link (compressed, without sound or pictures), so Blender doesn't have to search Downloads. A very large plan falls back to the newest matching download. Change the films folder in the add-on's preferences.

## Carry the plan into Learning Studio VP (0.4.4)
If Learning Studio VP (0.45.0 or newer) is installed, the FramePlot Film template switches it on too. Press **N**, open the **VP Plan** tab and click **Use My FramePlot Plan**. Your beats become the script, and your shots become the shot list (1A, 1B, 1C…) with their framing, lens, movement and frames, using the cameras FramePlot built. After a change in FramePlot, click **Update from FramePlot**: your takes, status and notes stay.

## The film folder
One folder per film, for example `Google Drive › FramePlot › On Air`. Clicking **Set up film folder** adds these subfolders:

| Folder | What goes in it |
|---|---|
| `models` | Blender sets, .glb/.usdz models, layouts sent to FramePlot |
| `previs` | Animatics rendered from Blender |
| `footage` | Real takes from the shoot |
| `sound` | Recordings and music |
| `plugins` | The Blender add-ons this film uses, at the versions the crew agreed on (see below) |
| `exports` | PDFs and crew packets from FramePlot |

In FramePlot, **Download my project** and save the file in the film folder, not in a subfolder.

### The `plugins` folder: one set of tools per film
Keep the exact add-on files the film uses in `plugins`, so every crew member and every lab machine uses the same versions. For a Canyon Ambush film that is:

| File | What it does | Who installs it |
|---|---|---|
| `frameplot-0.4.4.zip` | This add-on: plan, previs, Jetset, phone takes | Teacher, once per machine (Get Extensions › Install from Disk) |
| `learning_studio_vp-0.45.0-mac.zip` (Mac) or `-windows.zip` (PC) | Learning Studio VP ("Genesis"): Fall for the power throw, Throw Saber, Slice | Teacher, as its own guide says |
| `PewPew` (the copy with the macOS path fix) | Blaster bolts, flashes and scorches | Teacher (Add-ons › Install from Disk) |

- **One version per film.** If a tool is updated mid-project, the teacher puts the new file in `plugins` and removes the old one, so nobody mixes versions.
- **Add a `plugins/README.txt`** with one line per file: name, version, and where it came from. That's how a crew checks that a lab machine matches.
- The add-ons stay separate; they work side by side in the same Blender file. FramePlot builds the plan, Genesis and PewPew add the action.
- Only put tools here that the class is allowed to share. Paid add-ons stay with the teacher.

## The five steps in the FramePlot tab
1. **Film folder:** choose the folder, then click **Set up film folder**.
   - **Add footage (plate)** (0.4.1): choose a filmed plate, either a video or the first frame of a numbered image sequence. It writes `footage/<name>/<name>.mov` (square pixels, at most 1920 wide, for keying), `frames/` (numbered PNGs, for the camera tracker) and `footage.json`. It sets the scene's frame rate, frame range and size, and points CameraTracker 7 and Learning Studio at the files. Squeezed frames are stretched back out (1280×1080 → 1.5, 1440×1080 → 1.33, or type the pixel aspect). Phone rates such as 29.99 are snapped to 29.97. Uses the FFmpeg that comes with CameraTracker. From then on the plate sets the camera: the plan's camera switches on the timeline are turned off (the plan cameras stay, to compare). Learning Studio's Object Masking gets the footage and the full frame range too. The plan's stand-ins stop rendering (they stay visible as a guide). **Build scene** after that (say after a director's change) rebuilds only the plan part: it keeps the plate's camera, frame range, frame rate and size, and replaces the last build of that scene even if its heading has changed (0.4.2).
2. **FramePlot project:** click **Use newest project in folder**, pick a scene, then click **Build scene**. This makes:
   - a floor the size of your plan, with a horizon
   - set items as boxes and actors as plain human figures (mannequins, with feet and a nose that point the way they face), at the right size and facing the right way
   - one camera per shot, with its lens, height, tilt and sensor (moving shots follow their path)
   - the lights, aimed where FramePlot aims them. A plan with no lights gets a sun (moonlight for a NIGHT scene), and a sky to match, so a Lit render is never black
   - a shot-by-shot timeline: each shot lasts its time in FramePlot (4 s if none is set), the cameras switch on cue, and actors with a route walk during the shot that covers their beat

   **Build scene** again after you change the plan in FramePlot. It replaces the old build and never makes duplicates.
3. **Design the set:**
   - **Add model (Sketchfab, Fab…)** brings in a model you downloaded: a .zip straight from the site, or a .glb, .gltf, .fbx, .obj, .usdz or .blend file. Choose what it's for:
     - **Set / location**: the place the scene happens. Line its floor up with the stand-ins.
     - **Character**: first click an actor stand-in (for example *Actor · Sam*). The model stands where the stand-in stands, at its height, faces the way the stand-in faces, and walks with it. If the file has an **Idle** clip (game characters often start on another clip, such as a fall), it switches to Idle so the character stands. Public-domain (CC0) models need no credit; the add-on still asks for the link so the crew can find the model again. The stand-in becomes a wireframe and stays out of renders. **Build scene** again keeps the character on its stand-in.
     - **Prop**: placed at the 3D cursor, standing on the ground. A model bigger than the set, or one that would swallow a shot camera (a full-size ship, say), is placed just behind the set instead, and the message says how big it is. Move it (G) or scale it (S) into your shot.
     Zips are unpacked into `models`. **Credits are automatic:** Sketchfab downloads carry their title, author, licence and link, and the add-on writes them into `exports/credits.md` (and `credits.json`). For Fab and other sites, paste the model page's link, the author and the licence in the boxes on the right of the file window. A model without them is marked **Credit needed** in `credits.md` and in the panel. Credits also go back to FramePlot with **Send set to FramePlot**.
   - **Send set to Jetset** saves `<scene> - jetset.usdz` in `models`, ready for Lightcraft Jetset's AR view on an iPhone. It holds the set and (by default) the stand-in actors, small textures, and no cameras or lights. It also adds floor markers that Jetset calls **scene locators**: `sceneloc_set_centre`, plus one for each FramePlot camera (for example `sceneloc_S01_Booth_master`), placed where the camera stands and facing where it looks. In Jetset, set the origin on the floor where the operator stands, pick that shot's locator, and the planned set appears around you. To get the file onto the phone, use Autoshot's **Push USDZ to Jetset** while Jetset is open. Your own empties named `sceneloc_…` (no spaces) are sent too. Keep files well under 100 MB; the add-on warns about big files and over a million triangles.
   - **Send set to FramePlot** saves `<scene>.glb` and `<scene>.layout.json` into `models`. In FramePlot, open **Virtual production ▾ › Import Blender layout** and choose the `.layout.json`. Your moved cameras, lights and set pieces come back into the plan.
4. **See it:** press Play or scrub the timeline. The FramePlot panel shows what's on screen right now: the shot, the beat ("Beat 4 of 5"), the script line and how far into the shot you are. Use it to rehearse and time the action, such as a fight. Then pick **Quick (shapes)** (fast; our 17-second test took about 30 seconds) or **Lit (EEVEE)** (slower, uses the scene's lights), and click **Render animatic**. Every shot plays in order through its camera. With **Script under the picture** on, a bar below the picture shows the shot and lens, the beat happening now, and a clock (film time, and which second of the shot). Nothing covers the picture. Turn it off for a clean version. The .mp4 is saved in `previs`. A shot's beats share its time evenly.

5. **After the shoot (phone takes):** film with Jetset on an iPhone, process the take in Lightcraft's Autoshot app, and save the take's folder (with its `export.json` and video) in `footage`.
   - **Import phone take** and choose the `export.json`. It opens a new Blender scene called **Take · name** that shares your set. The phone's real camera moves through it, with its lens and the footage behind it. Your animatic scene isn't changed.
   - **Line up with shot:** click the take's camera, then shift-click the FramePlot camera for that shot, then press the button. The take now starts where the planned camera stood, facing the same way. Height and tilt stay the phone's own, so you can compare the plan with what was really filmed.
   - The footage sits on a card 2.5 m in front of the phone camera (or at the subject distance Autoshot measured). Anything farther away is hidden behind it. Hide **Footage card** to see the set, or look through the camera to see the footage as a background.

## Things to know
- Plan positions map to metres using FramePlot's **Set size**. The plan's centre is Blender's origin, and "up the page" is +Y.
- Stand-ins are simple shapes on purpose. Swap in real models with **Add location model**, or model them yourself.
- The `.glb` leaves out the stand-in actors, floor, cameras and lights. It holds only the set itself.
- Jetset: which way a locator "faces" in Jetset hasn't been checked on a phone yet. If the set appears turned, tell your teacher; it's one setting in the add-on.
- Phone takes: only the first camera in an `export.json` is brought in. Lens distortion, keying and room scans are left to Autoshot's own Blender add-on.
- Use demo names and made-up characters in any work you share outside the class.
