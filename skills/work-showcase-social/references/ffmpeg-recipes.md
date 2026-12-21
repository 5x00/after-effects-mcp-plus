# ffmpeg recipes

**Fallback and one-off reference.** The scripts in `scripts/` cover the normal workflow (inventory, render, carousel, QC). Use these commands when you need something the scripts don't do, or to debug a step by hand. They're tested patterns; substitute paths and values. Run commands from inside the output folder and use relative paths where possible, because the `subtitles` filter is fussy about escaping Windows drive letters and colons.

Contents: Probe · Look · Segments and framing · Comparisons · Assembly · Text overlays · Audio · Final encode · Stills, carousels, PDF · QC

---

## Probe

```bash
ffprobe -v error -show_entries format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels:stream_side_data=rotation -of json "clip.mp4"
```

- `pix_fmt` like `yuv422p10le`, `yuv444p…` or ProRes/DNxHR means you must convert to `yuv420p` before assembly.
- Image sequences: `-framerate 24 -i "render_%04d.png"` (match the sequence's real frame rate; ask if unknown). EXR may be linear, so check it isn't washed out or dark after conversion.
- Log/HDR footage (S-Log, HLG, PQ): flag it. Don't guess a grade; use a graded version if one exists.

## Look

Contact sheet, an even spread of frames (choose `fps` so you get about 16 frames: `fps=16/duration`):
```bash
ffmpeg -v error -i clip.mp4 -vf "fps=16/DURATION,scale=480:-2,tile=4x4:padding=4" -frames:v 1 -update 1 sheet_clip.jpg
```

Scene-change frames (cuts within a long clip):
```bash
ffmpeg -v error -i clip.mp4 -vf "select='gt(scene,0.3)',scale=480:-2,tile=4x4:padding=4" -fps_mode vfr -frames:v 1 -update 1 scenes_clip.jpg
ffmpeg -i clip.mp4 -vf "select='gt(scene,0.3)',showinfo" -f null - 2>&1 | grep -o "pts_time:[0-9.]*"
```

Single frame at a timestamp, for checking a money frame at full size:
```bash
ffmpeg -v error -ss 12.4 -i clip.mp4 -frames:v 1 -q:v 2 frame_12p4.jpg
```

## Segments and framing

Render every beat to a normalised segment first: same size, fps, pixel format and square pixels. Seek with `-ss` before `-i` (fast) and set the length with `-t`.

```bash
ffmpeg -v error -ss IN -t DUR -i src.mp4 -vf "FRAMING,fps=30,format=yuv420p,setsar=1" -an -c:v libx264 -crf 16 -preset veryfast work/seg_01.mp4
```

FRAMING options:

- **Subject-aware crop to 9:16 from landscape.** `X` is the subject position as a fraction (0 = left, 0.5 = centre, 1 = right), taken from the shot log:
  `crop=w=ih*9/16:h=ih:x=(iw-ow)*X:y=0,scale=1080:1920`
- **Crop to 4:5:** `crop=w=ih*4/5:h=ih:x=(iw-ow)*X:y=0,scale=1080:1350`
- **Slow pan within the crop** (the frame drifts across the subject; `x` is evaluated every frame):
  `crop=w=ih*9/16:h=ih:x='(iw-ow)*(0.3+0.4*t/DUR)':y=0,scale=1080:1920`
- **Punch-in zoom** (scale up, then crop centre):
  `scale=-2:1920*1.15,crop=1080:1920`
- **Fill** (keeps a wide composition whole over a blurred, darkened copy), as a filter_complex:
  ```
  -filter_complex "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:2,eq=brightness=-0.12[bg];[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,fps=30,format=yuv420p,setsar=1"
  ```
- **Native** (already the right ratio): `scale=1080:1920`
- **Speed:** add `setpts=PTS/1.5` for 1.5× faster or `setpts=PTS*2` for half speed. Slow-motion from 24/30 fps sources stutters, so only slow down high-frame-rate sources, or use `minterpolate=fps=60` as a last resort and check the result.

## Comparisons

**Stack**, two matched 16:9 shots in a 9:16 frame (top raw, bottom final). Trim both to the same length:
```bash
ffmpeg -v error -ss A_IN -t DUR -i viewport.mp4 -ss B_IN -t DUR -i final.mp4 -filter_complex "[0:v]scale=1080:608,setsar=1[a];[1:v]scale=1080:608,setsar=1[b];[a][b]vstack,pad=1080:1920:0:(oh-ih)/2:color=0x101010,fps=30,format=yuv420p" -an -c:v libx264 -crf 16 -preset veryfast work/seg_stack.mp4
```
Put the labels ("Viewport", "Final") in the `.ass` file, not burned in here.

**Wipe reveal**, a matched pair where the final wipes over the viewport. Prepare both as normalised segments of the *same shot range* (`seg_vp.mp4`, `seg_final.mp4`, same duration). `xfade` starts the second input at the offset, so trim the second input forward by the offset to keep the shots in sync:
```bash
ffmpeg -v error -i work/seg_vp.mp4 -i work/seg_final.mp4 -filter_complex "[1:v]trim=start=OFFSET,setpts=PTS-STARTPTS[f];[0:v][f]xfade=transition=wiperight:duration=WIPE_DUR:offset=OFFSET,format=yuv420p" -an -c:v libx264 -crf 16 -preset veryfast work/seg_wipe.mp4
```
Other useful transitions: `wipeleft`, `slideleft`, `circleopen`, `fade`, `fadewhite` (a white flash cut).

## Assembly

**Hard cuts** (all segments share codec and settings, so stream-copy them):
```bash
printf "file 'seg_01.mp4'\nfile 'seg_02.mp4'\n" > work/list.txt
ffmpeg -v error -f concat -safe 0 -i work/list.txt -c copy work/joined.mp4
```

**Transitions between segments:** chain `xfade`. Each offset is the running total of the previous durations minus the overlaps used so far: `offset_k = (d1 + … + dk) − k·T`, where T is the transition length.
```
[0][1]xfade=transition=fade:duration=0.3:offset=O1[v1];[v1][2]xfade=transition=fade:duration=0.3:offset=O2[v2]; …
```
Use mostly hard cuts. Save transitions for the reveal moments.

## Text overlays (ASS)

When a brand is in use, don't hand-write styles: generate the file with `scripts/brandkit.py` (`TextStyles(load_brand(dir), W, H, safe).write_ass(path, cues)`), so fonts, colours and margins come from the kit. The template below is for one-off work without the scripts.

Put all on-screen text in one `.ass` file per video and burn it in last. Template for 9:16 (change PlayResX/Y to 1080/1350 for 4:5, or 1920/1080 for 16:9):

```
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,Inter,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,0,3,8,90,160,330,1
Style: Label,Inter,52,&H00FFFFFF,&H00FFFFFF,&H00000000,&H99000000,1,0,0,0,100,100,0,0,3,18,0,2,90,160,520,1
Style: Small,Inter,40,&H00E6E6E6,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,2,2,90,160,470,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.20,0:00:02.20,Hook,,0,0,0,,{\fad(120,120)}None of this was filmed
Dialogue: 0,0:00:03.00,0:00:04.60,Label,,0,0,0,,{\fad(80,80)}A rough 3D sketch first
```
- Alignment 8 is top-centre and 2 is bottom-centre. The MarginV values above keep text inside the Reel safe zones; change them for other ratios.
- BorderStyle 3 draws a solid box behind the text (good for labels over busy footage).
- Use the brand font if one was given (pass `fontsdir`). Otherwise check what's installed with `fc-list` and use a clean sans.

Burn in, and use the same file for the clean version by skipping this step:
```bash
cd _social/ig-reel && ffmpeg -v error -i work/joined.mp4 -vf "subtitles=overlay.ass:fontsdir=fonts" -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p work/joined_text.mp4
```

LinkedIn `.srt`: write the same lines as plain SRT cues for the caption upload.

## Audio

Music under picture, trimmed and faded to the video length, normalised to about −14 LUFS:
```bash
ffmpeg -v error -i work/joined_text.mp4 -i music.mp3 -filter_complex "[1:a]atrim=0:VID_DUR,asetpts=PTS-STARTPTS,afade=t=in:d=0.2,afade=t=out:st=VID_DUR-1.5:d=1.5,loudnorm=I=-14:TP=-1.5:LRA=11[a]" -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart reel_9x16.mp4
```
To keep source audio, leave out `-an` when making segments and normalise the joined audio with `loudnorm` in the same way. Some platforms reject a video with no audio track; if that happens, add silence with `-f lavfi -i anullsrc=r=48000:cl=stereo -shortest`.

## Final encode

If the last step re-encoded, use these settings for that step (they meet every platform spec in `platforms.md`):
```
-c:v libx264 -profile:v high -pix_fmt yuv420p -r 30 -crf 18 -preset veryfast -movflags +faststart -c:a aac -b:a 192k -ar 48000
```
Use `-preset slow` only if the person asks for maximum quality; it takes 2–3× longer.

## Stills, carousels, PDF

Carousel slide from a money frame (crop 4:5 around the subject):
```bash
ffmpeg -v error -ss T -i src.mp4 -frames:v 1 -vf "crop=w=ih*4/5:h=ih:x=(iw-ow)*X:y=0,scale=1080:1350" -q:v 2 ig-carousel/02_detail.jpg
```

Text slide over a darkened frame, using an `.ass` file with PlayRes 1080×1350:
```bash
ffmpeg -v error -loop 1 -t 1 -i ig-carousel/work/bg.jpg -vf "eq=brightness=-0.25,subtitles=slide01.ass:fontsdir=fonts" -frames:v 1 -q:v 2 ig-carousel/01_hook.jpg
```

Video slide (4:5, at most 60 s): render it like a segment at 1080×1350 and encode it with the final settings.

PDF for a LinkedIn document from the slides (images only, in order):
```bash
pip install img2pdf --break-system-packages 2>/dev/null || pip install img2pdf
img2pdf ig-carousel/*.jpg -o linkedin/breakdown.pdf
```

Reel cover:
```bash
ffmpeg -v error -ss T -i ig-reel/reel_9x16_clean.mp4 -frames:v 1 -q:v 2 ig-reel/cover.jpg
```

## QC

```bash
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate,pix_fmt -of compact out.mp4
ffmpeg -v error -i out.mp4 -vf "blackdetect=d=0.1:pix_th=0.05" -an -f null - 2>&1 | grep black_start
ffmpeg -v error -i out.mp4 -af ebur128 -f null - 2>&1 | tail -n 12
```
Then pull frames at 0.0 s and 1.0 s and a contact sheet of the output (see Look), and view them.
