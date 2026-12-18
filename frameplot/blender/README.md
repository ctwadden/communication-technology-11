# Blender layouts and virtual production

Students can plan a scene in Blender, bring its floor marks into FramePlot, and compare the overhead plan with the camera frame. In LED-wall virtual production, the screen shows a virtual place behind a real set. The virtual camera and real camera need matching positions, height, sensor and lens. This small layout link helps students practise those decisions before working with a real camera.

Save the Blender file first. In Blender's Scripting workspace, open `export_frameplot.py` and choose Run Script. It writes `scene.frameplot.json` beside the saved Blender file. In FramePlot, choose **Import Blender layout (.json)** under **Virtual production ▾** below the save card. Review the names and counts, then add the items or replace the current scene. Download your FramePlot project to keep the result. The included `sample_scene.frameplot.json` contains only demo stand-ins: two cameras, three lights and five objects.

The exporter uses world positions, XYZ Euler rotations in radians and metres (including Blender's unit scale). FramePlot reverses Blender's Y axis so the overhead plan reads down the page, and centres the layout on the plan. Camera height comes from Z; object height comes from its bounding-box size and its base sits at centre Z minus half its height. Rotated or tilted objects become upright stand-ins with a floor rotation. Perspective cameras keep their focal length and sensor width; orthographic and panoramic cameras are skipped. Objects are simple boxes, not imported meshes. Lights become approximate cones and pools. They do not simulate exposure, shadows or LED-wall spill. Human-sized stand-ins are guessed as Actors; use the preview’s type selector to correct each guess.

For a class exercise, mark the floor where the imported actors and props stand. Match the real camera height, focal length and sensor size, then adjust the lights to match the virtual set. Compare the real frame with FramePlot’s Viewfinder. Discuss why a different sensor or lens changes the frame even when the floor marks stay the same. Use safe classroom lighting and demo layouts only.

## Real stage lamps (matching lighting)

Light the set in Blender, then use **Light Plot for the Stage** (Learning Studio VP add-on, VP Look › Lighting Match). It saves a one-page PDF and a `.json` beside it. In FramePlot, choose **Import real lamp plan (.json)** under **Virtual production ▾**. FramePlot places your studio lamps around the same actor, in metres, aimed at the actor's mark. Each lamp is labelled **Real** and has the role (key, fill, back), the stand distance and height, the dimmer, the colour or gel, and soft or hard light in its note. The Blender set lights are switched off so the Viewfinder shows what the real lamps give. In **Lighting**, **Show Blender set lights** and **Show real stage lamps** switch between the two. The printed lighting plan lists every lamp with its setup note, so the crew can set up the room to match the virtual set. Importing a new plot replaces the real lamps from the last one. Name the actor the same in Blender and FramePlot (for example `Actor · Maya` and Maya); otherwise the lamps are placed around the middle of the plan.

This is a one-way layout link for Phases 1 and 2. Sending a FramePlot project back into Blender is Phase 3 and is not included. Lens distortion, camera roll, animation, mesh detail and photometric lighting are outside this simple previs model.

Run this exporter on the teacher’s computer; Blender does not run on school Chromebooks.

The sample cameras use a 36 mm horizontal sensor: Master is Full (35 mm), and Close camera is Medium (50 mm), aimed at stand-in B.
