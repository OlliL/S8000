# Image evaluation

Input in `scans/`: the original scans of the board (800 dpi). `Bottom_0001/0002.jpeg` are the two halves of the
back, `Top_0001` to `Top_0006.jpeg` the front with four different directions of light.

Result:
- `../image.csv`: connections between IC pins that are visible in the image (hints, not measurements)
- `../image_uncertain.csv`: tracks that disappear under an IC and probably continue straight
  on. The test against the measurements showed contradictions here.
- `connections.json`: coordinates of all pads and vias, nets of both sides
- `manual_corrections.json`: spots that were decided by hand in the scan

Python with the packages numpy, scipy and opencv-python, intermediate files in `WDC_TMP`:

    export WDC_TMP=/path/to/work/folder

Back: 1_stitch, 2_solder_joints, `3_tracks.py 60 38 66`, 4_track_ends, 5_connect, 6_cross_check.
Front: v1 to v6 (alignment), `v7_tracks.py 95`, v8_connect, v9_cross_check.
Finally 7_save. `1a_basics.py` and `v0_load.py` are only read by the other scripts.
