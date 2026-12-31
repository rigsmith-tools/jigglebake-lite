<p align="center"><a href="https://rigsmith.itch.io/jigglebake"><img src="images/ponytail-physics-loop-blender.gif" alt="A ponytail swings in a loop in Blender, before and after JiggleBake" width="100%"></a><br><sub>Made with <b>JiggleBake</b>, the full version. The loop closes, no jump.</sub></p>

# How do you make a ponytail swing in a Blender animation?

Let a spring move the hair bones, then write that motion into the clip as ordinary keyframes. **JiggleBake Lite does both with one button, free**, for one ponytail, tail or ear. No cloth simulation, and nothing extra is needed to play it back.

<p align="center">
<a href="https://github.com/rigsmith-tools/jigglebake-lite/releases/latest"><img src="images/button-lite.png" alt="Download JiggleBake Lite, free" height="50"></a>
&nbsp;
<a href="https://rigsmith.itch.io/jigglebake"><img src="images/button-full.png" alt="Get JiggleBake, the full version" height="50"></a>
</p>

Blender 4.2 to 5.3. GPL-3.0-or-later. No account, no time limit.

## Free, and yours to keep

- Finds the ponytail, tail or ear by the names of its bones. Or you click a bone yourself.
- Bakes the whole chain, on a mesh of any size, in clips of up to 3,000 frames.
- Writes ordinary keyframes into a **copy** of your clip. Your own clip stays as it is.
- Three sliders: Stiffness, Damping, Gravity.

<details>
<summary>See the Lite on its own demo</summary>

<p align="center"><img src="images/swing-a-ponytail-in-blender.gif" alt="Side by side in Blender: on the left the ponytail stands off the head like a stick, on the right it trails and swings" width="440"><br><sub>The demo character inside the add-on, before and after one press.</sub></p>

</details>

## Three steps

1. Download `jigglebake_lite-0.4.0.zip` from **Releases**, don't unzip it. In Blender: **Edit > Preferences > Get Extensions**, the arrow at the top right, **Install from Disk**.
2. Select your character. It needs a rig with bones in the hair and a clip. Press **N** and open the **JiggleBake** tab.
3. Press **Bake This One**. It plays once, and the keys are there.

No character at hand? Press **Add Demo Character** first.

## One strand swings. Now the whole character.

The Lite bakes one part, for keeps. **Then you look at everything that is still stiff, and at the jump at the end of the walk.**

**JiggleBake** moves every ponytail, ear, tail and strap in one press, closes the loop and keeps the tips out of her back. Want it snappier than real life? Switch to Stylized and pick a look. When the walk changes, you press once more. That's all.

<p align="center"><a href="https://rigsmith.itch.io/jigglebake"><img src="images/lite-or-full.png" alt="JiggleBake Lite, free: One ponytail, tail or ear; Real keyframes, in a copy of your clip; Three sliders. JiggleBake, the full version: All loose parts in one press; Seamless Loop: no jump at the seam; Keeps the tips out of the body; Physics or five stylized looks; Export presets for engines" width="100%"></a></p>

<p align="center"><a href="https://rigsmith.itch.io/jigglebake"><img src="images/seamless-loop-hair-animation-blender.jpg" alt="Seamless Loop in JiggleBake: the last frame of the ponytail flows into the first" width="100%"></a></p>

<p align="center"><a href="https://rigsmith.itch.io/jigglebake"><img src="images/jiggle-physics-or-stylized-blender.jpg" alt="JiggleBake in Blender: springs and gravity, or a stylized whip with exact control" width="100%"></a></p>

**[Watch the film on YouTube](https://youtu.be/tMuqrG9Cs8Y)**

<p align="center">
<a href="https://github.com/rigsmith-tools/jigglebake-lite/releases/latest"><img src="images/button-lite.png" alt="Download JiggleBake Lite, free" height="50"></a>
&nbsp;
<a href="https://rigsmith.itch.io/jigglebake"><img src="images/button-full.png" alt="Get JiggleBake, the full version" height="50"></a>
</p>

## Limits of the Lite

- One part per press. For another, choose it in the list and press again.
- No collision: a long ponytail can swing into the back. More Stiffness or less Gravity helps.
- The end of a walk cycle doesn't meet its start by itself.

## Questions

### Can I do it by hand?

Yes. Copy the turn of the head to each hair bone and let every bone come two or three frames later than the one before it (Graph Editor, **G**, then **X**). It works for one short clip. Every change of the clip means doing it again.

### Will the swing work in Unity, Unreal or Godot?

The result is an ordinary bone animation with keyframes, the kind that glTF and FBX carry. We have not tested files made with the Lite inside the engines.

### Which numbers should I use for hair?

Start with the ones that are set: Stiffness 0.12, Damping 0.10, Gravity 0.30. Looser hair: less Stiffness. It never comes to rest: more Damping. It stands off the head: more Gravity.

### Can it do all the hair at once and loop?

The full version can. It moves all loose parts in one press, closes the loop and keeps the tips out of the body: [JiggleBake for Blender](https://rigsmith.itch.io/jigglebake).

## Something doesn't work?

Open an issue with your Blender version, the names of the hair bones and the sentence from the status bar.

Buttons with a lock belong to the full version. A click shows what it does. The same window opens after a bake, Esc closes it.

The code was written with the help of AI and tested in Blender 4.2, 4.5, 5.2 and 5.3 on Windows, macOS and Linux. License: GPL-3.0-or-later, the whole source is here.
