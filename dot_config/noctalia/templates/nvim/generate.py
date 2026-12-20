import argparse
import colorsys
import json
import os
import re

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_hex(value):
    return isinstance(value, str) and bool(HEX_RE.match(value.strip()))


def norm_hex(value):
    return value.strip().lower()


def hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip("#")
    return tuple(int(hex_str[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def rgb_to_hex(rgb):
    r, g, b = [max(0, min(255, round(x * 255))) for x in rgb]
    return f"#{r:02x}{g:02x}{b:02x}"


def hex_to_hsl(hex_str):
    r, g, b = hex_to_rgb(hex_str)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return [h * 360.0, s * 100.0, l * 100.0]


def hsl_to_hex(hsl):
    h = (hsl[0] % 360.0) / 360.0
    s = max(0.0, min(100.0, hsl[1])) / 100.0
    l = max(0.0, min(100.0, hsl[2])) / 100.0
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return rgb_to_hex((r, g, b))


def blend(hex_str1, hex_str2, alpha):
    r1, g1, b1 = hex_to_rgb(hex_str1)
    r2, g2, b2 = hex_to_rgb(hex_str2)
    return rgb_to_hex((
        r1 * alpha + r2 * (1.0 - alpha),
        g1 * alpha + g2 * (1.0 - alpha),
        b1 * alpha + b2 * (1.0 - alpha),
    ))


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055)**2.4


def relative_luminance(hex_str):
    r, g, b = hex_to_rgb(hex_str)
    return (0.2126 * _srgb_to_linear(r) + 0.7152 * _srgb_to_linear(g) +
            0.0722 * _srgb_to_linear(b))


def contrast_ratio(hex_a, hex_b):
    la = relative_luminance(hex_a)
    lb = relative_luminance(hex_b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def min_contrast(fg_hex, backgrounds):
    return min(contrast_ratio(fg_hex, bg) for bg in backgrounds)


def hue_diff(a, b):
    return (b - a + 180.0) % 360.0 - 180.0


def harmonize_hue(target_h, reference_h, weight=0.12, max_shift=15.0):
    diff = hue_diff(target_h, reference_h)
    shift = max(-max_shift, min(max_shift, diff * weight))
    return (target_h + shift) % 360.0


def best_on_color(bg_hex, dark_candidate, light_candidate):
    if contrast_ratio(dark_candidate,
                      bg_hex) >= contrast_ratio(light_candidate, bg_hex):
        return dark_candidate
    return light_candidate


def ensure_contrast(fg_hex, backgrounds, min_ratio, is_dark, max_ratio=None):
    """Adjust lightness along the color's hue until fg achieves target contrast on all backgrounds."""
    if not backgrounds:
        return fg_hex
    h, s, l = hex_to_hsl(fg_hex)

    def ok(cand):
        c = min_contrast(cand, backgrounds)
        if c < min_ratio:
            return False
        return max_ratio is None or c <= max_ratio

    if ok(fg_hex):
        return fg_hex

    # Determine direction toward higher contrast: dark bg -> lighter, light bg -> darker
    avg_bg_lum = sum(relative_luminance(b)
                     for b in backgrounds) / len(backgrounds)
    prefer_lighter = avg_bg_lum < 0.25 if max_ratio is None else is_dark

    best_cand = fg_hex
    best_dist = 999.0

    # Binary/grid search over lightness while preserving hue and saturation
    for step in range(201):
        cand_l = step * 0.5
        cand = hsl_to_hex([h, s, cand_l])
        c = min_contrast(cand, backgrounds)
        if c >= min_ratio and (max_ratio is None or c <= max_ratio):
            # Prefer candidates in the natural polarity and closest to original lightness
            polarity_penalty = 0.0
            if prefer_lighter and cand_l < l or not prefer_lighter and cand_l > l:
                polarity_penalty = 50.0
            dist = abs(cand_l - l) + polarity_penalty
            if dist < best_dist:
                best_dist = dist
                best_cand = cand

    if best_dist < 999.0:
        return best_cand

    # If saturation blocked reaching contrast, relax saturation
    for sat_scale in (0.75, 0.5, 0.25, 0.0):
        for step in range(201):
            cand_l = step * 0.5
            cand = hsl_to_hex([h, s * sat_scale, cand_l])
            c = min_contrast(cand, backgrounds)
            if c >= min_ratio and (max_ratio is None or c <= max_ratio):
                return cand

    # Final fallback: pick whichever extreme (black or white) has higher contrast
    best = fg_hex
    best_cr = min_contrast(fg_hex, backgrounds)
    for extreme in ("#ffffff", "#000000"):
        cr = min_contrast(extreme, backgrounds)
        if cr > best_cr:
            best_cr = cr
            best = extreme
    return best


def ensure_bg_contrast(bg_hex, fg_candidates, min_ratio, prefer_dark):
    """Ensure a subtle surface/selection background still allows all fg_candidates >= min_ratio."""
    if all(contrast_ratio(fg, bg_hex) >= min_ratio for fg in fg_candidates):
        return bg_hex
    h, s, l = hex_to_hsl(bg_hex)
    for delta in range(1, 60):
        cand_l = max(2.0, l - delta) if prefer_dark else min(98.0, l + delta)
        cand = hsl_to_hex([h, s, cand_l])
        if all(contrast_ratio(fg, cand) >= min_ratio for fg in fg_candidates):
            return cand
    return bg_hex


def avoid_exact_bg_match(hex_color, forbidden_bg, is_dark):
    """Ensure opaque Neovim bg never equals Kitty default_bg byte-for-byte.

    Kitty treats any cell whose RGB matches default_bg (bg_colors0) as using
    background_opacity; nudging by 1 channel step keeps visual parity while
    making Neovim's opaque mode genuinely opaque inside Kitty.
    """
    if not forbidden_bg or norm_hex(hex_color) != norm_hex(forbidden_bg):
        return hex_color
    hx = norm_hex(hex_color).lstrip("#")
    r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
    step = 1 if is_dark else -1
    if is_dark:
        b = min(255, b + step) if b < 255 else b - 1
    else:
        b = max(0, b + step) if b > 0 else b + 1
    return f"#{r:02x}{g:02x}{b:02x}"


def parse_input(input_arg, mode_override=None):
    """Accept either a JSON file path, raw JSON string, or raw #RRGGBB string."""
    raw = input_arg.strip()
    data = {}
    if os.path.isfile(raw):
        with open(raw, "r", encoding="utf-8") as f:
            content = f.read().strip()
        if content.startswith("{"):
            data = json.loads(content)
        else:
            first = content.splitlines()[0].strip() if content else ""
            data = {"primary": first}
    elif raw.startswith("{"):
        data = json.loads(raw)
    else:
        data = {"primary": raw}

    primary = data.get("primary")
    if not is_hex(primary):
        raise ValueError(f"Invalid primary HEX color: {primary!r}")

    mode = mode_override or data.get("mode") or "dark"
    if mode not in ("dark", "light"):
        mode = "dark"

    cleaned = {
        k: norm_hex(v)
        for k, v in data.items() if k != "mode" and is_hex(v)
    }
    cleaned["primary"] = norm_hex(primary)
    return cleaned, mode


def build_theme(inputs, mode="dark"):
    if isinstance(inputs, str):
        inputs = {"primary": norm_hex(inputs)}

    p_raw = norm_hex(inputs["primary"])
    p_h, p_s, p_l = hex_to_hsl(p_raw)
    is_dark = mode == "dark"

    # Clamp neutral tint saturation so gray or ultra-vivid primaries don't break surfaces
    neutral_s = max(6.0, min(p_s * 0.22, 16.0))
    if p_s < 8.0:
        neutral_s = max(3.0, p_s * 0.5)

    # 1. Surface hierarchy (prefer Noctalia roles, fallback to primary-derived neutrals)
    # Dark backgrounds get a gentle tint toward primary;
    # keep dark surfaces close enough to Kitty's terminal_background so transparent overlays don't look heavy.
    term_bg = inputs.get("terminal_background")
    dark_tint = inputs.get("primary_container") or p_raw
    if inputs.get("surface"):
        bg_seed = blend(p_raw, inputs["surface"], 0.05) if is_dark else inputs["surface"]
    else:
        bg_seed = hsl_to_hex([p_h, min(26.0, max(12.0, p_s * 0.30)) if is_dark else neutral_s, 11.0 if is_dark else 96.5])
    if is_dark and inputs.get("surface"):
        # Keep the primary hue tint while clamping lightness near surface so dark bg isn't lifted too far
        sh, ss, sl = hex_to_hsl(bg_seed)
        _, _, surf_l = hex_to_hsl(inputs["surface"])
        bg_seed = hsl_to_hex([sh, ss, min(sl, surf_l + 2.2)])
    bg = avoid_exact_bg_match(bg_seed, term_bg, is_dark)

    bg_deep_raw = (inputs.get("surface_container_lowest")
                   or inputs.get("surface_dim")
                   or hsl_to_hex([p_h, min(22.0, neutral_s + 4.0) if is_dark else neutral_s, 8.5 if is_dark else 90.0]))
    bg_dim_raw = (inputs.get("surface_container")
                  or inputs.get("surface_container_low")
                  or hsl_to_hex([p_h, min(24.0, neutral_s + 6.0) if is_dark else neutral_s, 15.0 if is_dark else 92.5]))
    bg_hl_raw = (inputs.get("surface_container_high")
                 or inputs.get("surface_container_highest")
                 or hsl_to_hex([p_h, min(26.0, neutral_s + 8.0) if is_dark else neutral_s, 20.5 if is_dark else 88.0]))
    float_bg_raw = inputs.get("surface_container_low") or bg_dim_raw

    if is_dark:
        bg_deep = blend(dark_tint, bg_deep_raw, 0.05)
        bg_dim = blend(dark_tint, bg_dim_raw, 0.08)
        bg_highlight = blend(dark_tint, bg_hl_raw, 0.10)
        float_bg = blend(dark_tint, float_bg_raw, 0.07)
    else:
        bg_deep, bg_dim, bg_highlight, float_bg = bg_deep_raw, bg_dim_raw, bg_hl_raw, float_bg_raw

    # Keep background hierarchy distinct if fallback/input roles collapse
    if contrast_ratio(bg, bg_dim) < 1.06:
        bh, bs, bl = hex_to_hsl(bg)
        bg_dim = hsl_to_hex([bh, bs, bl + (4.0 if is_dark else -4.0)])
    if contrast_ratio(bg_dim, bg_highlight) < 1.08:
        bh, bs, bl = hex_to_hsl(bg_dim)
        bg_highlight = hsl_to_hex([bh, bs, bl + (5.5 if is_dark else -5.0)])

    bg_deep = avoid_exact_bg_match(bg_deep, term_bg, is_dark)
    bg_dim = avoid_exact_bg_match(bg_dim, term_bg, is_dark)
    bg_highlight = avoid_exact_bg_match(bg_highlight, term_bg, is_dark)
    float_bg = avoid_exact_bg_match(float_bg, term_bg, is_dark)

    term_bg = term_bg or bg
    ref_bgs = [bg, bg_dim, term_bg]

    # 2. Foreground hierarchy
    dark_ink = "#18181c"
    light_ink = "#f4f4f8"

    fg_seed = inputs.get("on_surface") or hsl_to_hex(
        [p_h, min(14.0, neutral_s + 4.0), 91.0 if is_dark else 16.0])
    fg = ensure_contrast(fg_seed, ref_bgs, 7.0, is_dark)

    fg_muted_seed = inputs.get("on_surface_variant") or hsl_to_hex(
        [p_h, min(18.0, neutral_s + 6.0), 74.0 if is_dark else 34.0])
    fg_muted = ensure_contrast(fg_muted_seed, ref_bgs, 4.7, is_dark)

    # Soft yet legible comments (target 3.3:1 - 4.3:1 against bg & term_bg)
    comment_seed = blend(fg_muted, bg, 0.62 if is_dark else 0.66)
    comment = ensure_contrast(comment_seed, [bg, term_bg],
                              3.4,
                              is_dark,
                              max_ratio=4.35)

    # Receded line numbers & guides (~2.3:1 - 3.1:1)
    fg_gutter_seed = blend(fg_muted, bg, 0.36 if is_dark else 0.40)
    fg_gutter = ensure_contrast(fg_gutter_seed, [bg, term_bg],
                                2.25,
                                is_dark,
                                max_ratio=3.15)
    fg_dark = ensure_contrast(blend(fg_muted, bg, 0.50), [bg, term_bg],
                              2.8,
                              is_dark,
                              max_ratio=3.8)

    border_seed = inputs.get("outline_variant") or hsl_to_hex(
        [p_h, max(8.0, neutral_s), 30.0 if is_dark else 72.0])
    border = ensure_contrast(border_seed, [bg, float_bg, term_bg],
                             1.75,
                             is_dark,
                             max_ratio=3.2)

    outline_seed = inputs.get("outline") or hsl_to_hex(
        [p_h, max(12.0, neutral_s + 4.0), 46.0 if is_dark else 52.0])
    border_highlight_raw = ensure_contrast(p_raw, [bg, float_bg, term_bg], 3.2,
                                           is_dark)

    # 3. Primary tokens (keep primary immutable!)
    primary_fg = ensure_contrast(p_raw, ref_bgs, 4.6, is_dark)
    if is_dark:
        primary_dim = hsl_to_hex(
            [p_h, max(20.0, p_s * 0.85),
             max(38.0, p_l - 16.0)])
        primary_bright_seed = hsl_to_hex([
            p_h,
            max(min(p_s + 12.0, 92.0), 45.0 if p_s > 12 else p_s),
            min(82.0, max(72.0, p_l + 8.0)),
        ])
    else:
        primary_dim = hsl_to_hex(
            [p_h, max(20.0, p_s * 0.85),
             min(64.0, p_l + 14.0)])
        primary_bright_seed = hsl_to_hex([
            p_h,
            max(min(p_s + 12.0, 90.0), 45.0 if p_s > 12 else p_s),
            max(28.0, min(36.0, p_l - 10.0)),
        ])
    primary_bright = ensure_contrast(primary_bright_seed, ref_bgs, 4.8,
                                     is_dark)
    primary_dim = ensure_contrast(primary_dim, [bg, bg_dim], 3.2, is_dark)

    on_primary_seed = inputs.get("on_primary")
    if on_primary_seed and contrast_ratio(on_primary_seed, p_raw) >= 4.5:
        on_primary = on_primary_seed
    else:
        on_primary = ensure_contrast(best_on_color(p_raw, dark_ink, light_ink),
                                     [p_raw], 4.6, not is_dark)

    # 4. Secondary & Tertiary accents from Noctalia (or harmonic derivation)
    sec_seed = inputs.get("secondary") or hsl_to_hex(
        [(p_h + 35.0) % 360.0,
         max(38.0, min(p_s, 72.0)), 72.0 if is_dark else 40.0])
    ter_seed = inputs.get("tertiary") or hsl_to_hex(
        [(p_h - 45.0) % 360.0,
         max(42.0, min(p_s, 78.0)), 74.0 if is_dark else 40.0])
    secondary = ensure_contrast(sec_seed, ref_bgs, 4.6, is_dark)
    tertiary = ensure_contrast(ter_seed, ref_bgs, 4.6, is_dark)

    # 5. Syntax palette: fixed semantic anchors slightly harmonized toward primary (<= 15 deg)
    harmonize_w = 0.14 if p_s >= 15.0 else 0.0
    red_h = harmonize_hue(356.0, p_h, harmonize_w, 12.0)
    maroon_h = harmonize_hue(342.0, p_h, harmonize_w, 12.0)
    orange_h = harmonize_hue(24.0, p_h, harmonize_w, 12.0)
    peach_h = harmonize_hue(32.0, p_h, harmonize_w, 12.0)
    yellow_h = harmonize_hue(46.0, p_h, harmonize_w, 12.0)
    green_h = harmonize_hue(136.0, p_h, harmonize_w, 14.0)
    teal_h = harmonize_hue(168.0, p_h, harmonize_w, 14.0)
    cyan_h = harmonize_hue(190.0, p_h, harmonize_w, 14.0)
    sky_h = harmonize_hue(202.0, p_h, harmonize_w, 14.0)
    sapphire_h = harmonize_hue(210.0, p_h, harmonize_w, 14.0)
    blue_h = harmonize_hue(224.0, p_h, harmonize_w, 14.0)
    lavender_h = harmonize_hue(248.0, p_h, harmonize_w, 14.0)
    purple_h = harmonize_hue(274.0, p_h, harmonize_w, 14.0)
    mauve_h = harmonize_hue(286.0, p_h, harmonize_w, 14.0)
    pink_h = harmonize_hue(322.0, p_h, harmonize_w, 12.0)
    flamingo_h = harmonize_hue(6.0, p_h, harmonize_w, 12.0)
    rosewater_h = harmonize_hue(16.0, p_h, harmonize_w, 12.0)

    def make_syntax(h, s_dark, l_dark, s_light, l_light, min_cr=4.6):
        seed = hsl_to_hex([
            h, s_dark if is_dark else s_light, l_dark if is_dark else l_light
        ])
        return ensure_contrast(seed, ref_bgs, min_cr, is_dark)

    red = make_syntax(red_h, 82, 68, 78, 42)
    maroon = make_syntax(maroon_h, 74, 70, 72, 42)
    orange = make_syntax(orange_h, 84, 68, 86, 38)
    peach = make_syntax(peach_h, 82, 72, 84, 37)
    yellow = make_syntax(yellow_h, 82, 72, 86, 34)
    green = make_syntax(green_h, 68, 66, 72, 34)
    teal = make_syntax(teal_h, 66, 66, 74, 33)
    cyan = make_syntax(cyan_h, 72, 68, 78, 34)
    sky = make_syntax(sky_h, 72, 72, 74, 37)
    sapphire = make_syntax(sapphire_h, 76, 69, 78, 38)
    blue = make_syntax(blue_h, 82, 73, 80, 44)
    lavender = make_syntax(lavender_h, 74, 77, 70, 46)
    purple = make_syntax(purple_h, 76, 74, 72, 44)
    mauve = make_syntax(mauve_h, 72, 74, 70, 43)
    pink = make_syntax(pink_h, 78, 74, 74, 43)
    flamingo = make_syntax(flamingo_h, 72, 75, 68, 43)
    rosewater = make_syntax(rosewater_h, 64, 80, 60, 43)

    red_dim = ensure_contrast(blend(red, bg, 0.72), [bg, bg_dim], 3.3, is_dark)
    blue_dim = ensure_contrast(blend(blue, bg, 0.72), [bg, bg_dim], 3.3,
                               is_dark)
    blue_bright = make_syntax(blue_h, 88, 79, 84, 38)
    green_bright = make_syntax(green_h, 76, 73, 76, 30)
    green_dim = ensure_contrast(blend(green, bg, 0.72), [bg, bg_dim], 3.3,
                                is_dark)

    # 6. Stable Git & Diagnostic semantics (info follows primary; git.change avoids red/green collision)
    err_seed = inputs.get("error") or hsl_to_hex(
        [356.0, 82.0, 68.0 if is_dark else 42.0])
    # Keep error clearly in red/coral family
    eh, _, _ = hex_to_hsl(err_seed)
    if 40.0 < eh < 325.0:
        err_seed = red
    diag_error = ensure_contrast(err_seed, ref_bgs, 4.6, is_dark)
    diag_warn = yellow
    diag_hint = teal
    diag_info = primary_fg

    git_add = green
    git_delete = diag_error
    # If primary is close to red or green/teal, steer git.change to blue so add/change/delete stay distinct
    p_dist_red = min(abs(hue_diff(p_h, 0.0)), abs(hue_diff(p_h, 350.0)))
    p_dist_green = abs(hue_diff(p_h, 140.0))
    if p_s >= 18.0 and p_dist_red > 28.0 and p_dist_green > 28.0:
        git_change = primary_fg
    else:
        git_change = blue

    # 7. Interactive states: CursorLine, Visual Selection, Search, Diff
    # Anchor overlays on term_bg (what shows behind transparent Normal) so CursorLine stays subtle
    # while staying clearly separated from opaque bg as well.
    cl_tint = primary_fg if is_dark else (inputs.get("primary_container") or primary_fg)
    cl_base = term_bg if is_dark else bg
    cursor_line = blend(cl_tint, cl_base, 0.06 if is_dark else 0.07)
    if is_dark:
        if contrast_ratio(cursor_line, term_bg) < 1.09 or contrast_ratio(cursor_line, bg) < 1.06:
            cursor_line = blend(primary_fg, bg, 0.07)
    elif contrast_ratio(cursor_line, bg) < 1.07:
        cursor_line = blend(primary_fg, bg, 0.07)
    cursor_line = ensure_bg_contrast(cursor_line,
                                     [fg, blue, green, yellow, purple], 4.5,
                                     is_dark)

    if is_dark:
        sel_tint = inputs.get("primary_container") or p_raw
        selection = blend(sel_tint, term_bg, 0.30 if inputs.get("primary_container") else 0.20)
        if contrast_ratio(selection, term_bg) < 1.24:
            selection = blend(primary_fg, term_bg, 0.20)
        selection = ensure_bg_contrast(selection,
                                       [fg, blue, green, yellow, purple, red],
                                       4.5, is_dark)
    else:
        # In light mode (especially transparent over Kitty), primary_container blends away;
        # use primary_fg at ~0.26 alpha for a clear selection band while keeping text >= 4.5:1
        # and syntax accents >= 3.2:1.
        selection = blend(primary_fg, bg, 0.26)
        if contrast_ratio(selection, bg) < 1.32:
            selection = blend(primary_fg, bg, 0.32)
        selection = ensure_bg_contrast(selection, [fg], 6.0, is_dark)
        selection = ensure_bg_contrast(selection,
                                       [blue, green, yellow, purple, red],
                                       3.2, is_dark)
    on_selection = ensure_contrast(fg, [selection], 5.5, is_dark)

    # Normal search uses tertiary_container/tertiary (distinct hue from primary selection)
    if is_dark:
        search_tint = inputs.get("tertiary_container") or tertiary
        bg_search = blend(search_tint, term_bg, 0.36 if inputs.get("tertiary_container") else 0.22)
        if contrast_ratio(bg_search, term_bg) < 1.32 or contrast_ratio(bg_search, selection) < 1.10:
            bg_search = blend(tertiary, term_bg, 0.24)
    else:
        bg_search = blend(tertiary, bg, 0.28)
        if contrast_ratio(bg_search, selection) < 1.10:
            bg_search = blend(tertiary, bg, 0.34)
    bg_search = ensure_bg_contrast(bg_search, [fg], 4.8, is_dark)
    on_search = ensure_contrast(fg, [bg_search], 5.2, is_dark)

    # IncSearch / CurSearch uses solid primary + on_primary
    bg_inc_search = p_raw
    on_inc_search = on_primary

    # 8. Diagnostic & Diff translucent backgrounds (lighter alpha so transparent overlays stay airy)
    diag_alpha = 0.11 if is_dark else 0.12
    bg_error = ensure_bg_contrast(blend(diag_error, term_bg, diag_alpha),
                                  [diag_error, fg], 4.5, is_dark)
    bg_warn = ensure_bg_contrast(blend(diag_warn, term_bg, diag_alpha),
                                 [diag_warn, fg], 4.5, is_dark)
    bg_info = ensure_bg_contrast(blend(diag_info, term_bg, diag_alpha),
                                 [diag_info, fg], 4.5, is_dark)
    bg_hint = ensure_bg_contrast(blend(diag_hint, term_bg, diag_alpha),
                                 [diag_hint, fg], 4.5, is_dark)

    diff_alpha = 0.11 if is_dark else 0.13
    diff_add = ensure_bg_contrast(blend(git_add, term_bg, diff_alpha),
                                  [fg, blue, yellow, purple], 4.5, is_dark)
    diff_change = ensure_bg_contrast(blend(git_change, term_bg, diff_alpha),
                                     [fg, blue, green, yellow], 4.5, is_dark)
    diff_delete = ensure_bg_contrast(blend(git_delete, term_bg, diff_alpha),
                                     [fg, red, yellow], 4.5, is_dark)
    diff_text = ensure_bg_contrast(blend(git_change, term_bg, 0.20 if is_dark else 0.22),
                                   [fg, blue, green, yellow], 4.5, is_dark)

    # 9. Mode / badge contrast foregrounds
    on_secondary = ensure_contrast(
        inputs.get("on_secondary")
        or best_on_color(secondary, dark_ink, light_ink),
        [secondary],
        4.6,
        not is_dark,
    )
    on_tertiary = ensure_contrast(
        inputs.get("on_tertiary")
        or best_on_color(tertiary, dark_ink, light_ink),
        [tertiary],
        4.6,
        not is_dark,
    )
    on_error = ensure_contrast(
        inputs.get("on_error")
        or best_on_color(diag_error, dark_ink, light_ink),
        [diag_error],
        4.6,
        not is_dark,
    )

    on_badge = {
        "primary":
        on_primary,
        "primary_bright":
        ensure_contrast(
            best_on_color(primary_bright, dark_ink, light_ink),
            [primary_bright],
            4.6,
            not is_dark,
        ),
        "secondary":
        on_secondary,
        "tertiary":
        on_tertiary,
        "green":
        ensure_contrast(best_on_color(green, dark_ink, light_ink), [green],
                        4.6, not is_dark),
        "pink":
        ensure_contrast(best_on_color(pink, dark_ink, light_ink), [pink], 4.6,
                        not is_dark),
        "red":
        ensure_contrast(best_on_color(red, dark_ink, light_ink), [red], 4.6,
                        not is_dark),
        "yellow":
        ensure_contrast(best_on_color(yellow, dark_ink, light_ink), [yellow],
                        4.6, not is_dark),
        "purple":
        ensure_contrast(best_on_color(purple, dark_ink, light_ink), [purple],
                        4.6, not is_dark),
        "teal":
        ensure_contrast(best_on_color(teal, dark_ink, light_ink), [teal], 4.6,
                        not is_dark),
        "blue":
        ensure_contrast(best_on_color(blue, dark_ink, light_ink), [blue], 4.6,
                        not is_dark),
        "orange":
        ensure_contrast(best_on_color(orange, dark_ink, light_ink), [orange],
                        4.6, not is_dark),
        "error":
        on_error,
    }

    terminal_black = ensure_contrast(
        hsl_to_hex([p_h, neutral_s, 26.0 if is_dark else 76.0]),
        [bg, term_bg],
        1.5,
        is_dark,
    )

    return {
        "mode": mode,
        "primary": p_raw,
        "primary_fg": primary_fg,
        "primary_dim": primary_dim,
        "primary_bright": primary_bright,
        "on_primary": on_primary,
        "secondary": secondary,
        "on_secondary": on_secondary,
        "tertiary": tertiary,
        "on_tertiary": on_tertiary,
        "bg": bg,
        "bg_dim": bg_dim,
        "bg_deep": bg_deep,
        "bg_highlight": bg_highlight,
        "bg_search": bg_search,
        "on_search": on_search,
        "bg_inc_search": bg_inc_search,
        "on_inc_search": on_inc_search,
        "terminal_bg": term_bg,
        "fg": fg,
        "fg_muted": fg_muted,
        "fg_gutter": fg_gutter,
        "fg_dark": fg_dark,
        "border": border,
        "border_highlight": border_highlight_raw,
        "outline": ensure_contrast(outline_seed, ref_bgs, 2.5, is_dark),
        "selection": selection,
        "on_selection": on_selection,
        "cursor_line": cursor_line,
        "float": {
            "bg": float_bg,
            "fg": fg,
            "border": border,
            "border_highlight": border_highlight_raw,
        },
        "blue": blue,
        "blue_dim": blue_dim,
        "blue_bright": blue_bright,
        "cyan": cyan,
        "green": green,
        "green_dim": green_dim,
        "green_bright": green_bright,
        "yellow": yellow,
        "orange": orange,
        "red": red,
        "red_dim": red_dim,
        "purple": purple,
        "pink": pink,
        "comment": comment,
        "terminal_black": terminal_black,
        "rosewater": rosewater,
        "flamingo": flamingo,
        "mauve": mauve,
        "maroon": maroon,
        "peach": peach,
        "teal": teal,
        "sky": sky,
        "sapphire": sapphire,
        "lavender": lavender,
        "on": on_badge,
        "git": {
            "add": git_add,
            "change": git_change,
            "delete": git_delete,
        },
        "diag": {
            "error": diag_error,
            "warn": diag_warn,
            "info": diag_info,
            "hint": diag_hint,
            "bg_error": bg_error,
            "bg_warn": bg_warn,
            "bg_info": bg_info,
            "bg_hint": bg_hint,
        },
        "diff": {
            "add": diff_add,
            "change": diff_change,
            "delete": diff_delete,
            "text": diff_text,
        },
    }


def main():
    parser = argparse.ArgumentParser(
        description=
        "Generate dynamic single-mode JSON palette from Noctalia roles or primary HEX."
    )
    parser.add_argument(
        "primary",
        help=
        "Path to Noctalia template output JSON/HEX, raw JSON, or #RRGGBB HEX.",
    )
    parser.add_argument("output", help="Output JSON file path")
    parser.add_argument(
        "--mode",
        choices=["dark", "light"],
        default=None,
        help=
        "Override mode ('dark' or 'light'); defaults to template mode or dark.",
    )
    args = parser.parse_args()

    inputs, mode = parse_input(args.primary, mode_override=args.mode)
    palette = build_theme(inputs, mode=mode)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(palette, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
