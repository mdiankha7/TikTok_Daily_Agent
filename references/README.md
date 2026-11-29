# Reference slideshows

Screenshots of slideshows from creators whose style you want to learn from.
One folder per creator, one folder per post, slides numbered in order (01 = cover):

```
references/
└── creator_name/
    └── post_01/
        ├── 01.png
        ├── 02.png
        └── caption.txt   (optional)
```

`caption.txt` (optional):
```
caption: the fit that got me through november
hashtags: #mensfashion #fallfits #streetwear
views: 1.2M
likes: 84K
```

Then run `.venv/bin/python study_references.py`. It writes `style_notes.txt`, which the daily
planner uses. Only this README is committed; the screenshots stay private.
