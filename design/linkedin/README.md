# LinkedIn banner

1584 × 396 px, LinkedIn's banner size, in the portfolio's style.

1. Edit the settings at the top of `banner.py`: the photos (any image in `docs/assets/img`), their order, widths, crop focus, captions (or `CAPTIONS = False` for none).
2. Run `python3 design/linkedin/banner.py && node design/linkedin/render.js`.
3. Upload `banner@2x.png` to LinkedIn (sharper on high-density screens) or `banner.png`.

`preview-desktop.png` and `preview-phone.png` show where LinkedIn's profile photo lands, so nothing important ends up under it. The PNGs are build outputs and stay out of git.
