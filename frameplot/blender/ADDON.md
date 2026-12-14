# FramePlot for Blender (add-on v0.3)

The add-on links a FramePlot plan to Blender. You plan the script and shots in FramePlot, build the scene in Blender, design the set, and watch it all play as an animatic. Every file stays in one film folder.

**You need:** Blender 4.2 or newer, on a Mac or PC (Blender doesn't run on Chromebooks). Google Drive for desktop is the easiest way to keep the film folder in Drive.

## Install (once per computer)
1. Download `frameplot-0.3.2.zip`. Keep a copy in the film folder's `plugins` folder.
2. In Blender, go to **Edit › Preferences › Get Extensions**, open the **⌄** menu (top right), choose **Install from Disk…** and pick the zip.
3. In the 3D Viewport, press **N** and open the **FramePlot** tab.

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
| `frameplot-0.3.2.zip` | This add-on: plan, previs, Jetset, phone takes | Teacher, once per machine (Get Extensions › Install from Disk) |
| `learning_studio_vp-0.41.0-mac.zip` (Mac) or the PC build | Learning Studio VP ("Genesis"): Fall for the power throw, Throw Saber, Slice | Teacher, as its own guide says |
| `PewPew` (the copy with the macOS path fix) | Blaster bolts, flashes and scorches | Teacher (Add-ons › Install from Disk) |

- **One version per film.** If a tool is updated mid-project, the teacher puts the new file in `plugins` and removes the old one, so nobody mixes versions.
- **Add a `plugins/README.txt`** with one line per file: name, version, and where it came from. That's how a crew checks that a lab machine matches.
- The add-ons stay separate; they work side by side in the same Blender file. FramePlot builds the plan, Genesis and PewPew add the action.
- Only put tools here that the class is allowed to share. Paid add-ons stay with the teacher.

## The five steps in the FramePlot tab
1. **Film folder:** choose the folder, then click **Set up film folder**.
2. **FramePlot project:** click **Use newest project in folder**, pick a scene, then click **Build scene**. This makes:
   - a floor the size of your plan, with a horizon
   - set items as boxes and actors as figures, at the right size and facing the right way
   - one camera per shot, with its lens, height, tilt and sensor (moving shots follow their path)
   - the lights, aimed where FramePlot aims them
   - a shot-by-shot timeline: each shot lasts its time in FramePlot (4 s if none is set), the cameras switch on cue, and actors with a route walk during the shot that covers their beat

   **Build scene** again after you change the plan in FramePlot. It replaces the old build and never makes duplicates.
3. **Design the set:**
   - **Add location model** brings in a model from `models` (.glb, .fbx, .obj, .usdz or .blend). Line its floor up with the stand-ins.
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
