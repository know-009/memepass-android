"""밈패스 앱 아이콘 생성기.

물음표·느낌표를 살짝 기울인 "?!" 를 웜 오렌지→코랄 그라데이션 위에 올린다.
레거시 런처 아이콘(둥근 사각/원)과 Android 8+ 어댑티브 아이콘(전경 PNG + 그라데이션 배경)을
한 번에 만든다.

    python3 tools/make_icons.py
"""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(HERE, "app", "src", "main", "res")
FONT = os.path.join(os.path.dirname(HERE), "fonts", "BlackHanSans-Regular.ttf")

SS = 4  # 슈퍼샘플링 배율

# 밈패스 시그니처: 웜 오렌지 → 비비드 코랄/핑크 → 딥 플럼
STOPS = [
    (0.00, (255, 154, 60)),    # #FF9A3C warm orange
    (0.42, (255, 77, 109)),    # #FF4D6D vivid coral
    (0.78, (214, 32, 96)),     # #D62060
    (1.00, (122, 12, 54)),     # #7A0C36 deep plum
]
TILT = -12          # 오른쪽으로 살짝 기울임 (도)


def gradient(size):
    """135도 대각선 그라데이션"""
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2.0 * (size - 1))
            col = STOPS[-1][1]
            for i in range(len(STOPS) - 1):
                a, ca = STOPS[i]
                b, cb = STOPS[i + 1]
                if a <= t <= b:
                    f = (t - a) / (b - a) if b > a else 0
                    col = tuple(int(ca[k] + (cb[k] - ca[k]) * f) for k in range(3))
                    break
            px[x, y] = col
    return img


def glyph_layer(canvas, glyph_w_ratio, color=(255, 255, 255), shadow=True):
    """투명 캔버스 위에 기울인 ?! 를 그린다."""
    size = canvas
    big = size * SS
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))

    target_w = int(big * glyph_w_ratio)
    # 원하는 폭에 맞는 폰트 크기 찾기
    fs = target_w
    while fs > 8:
        f = ImageFont.truetype(FONT, fs)
        bbox = f.getbbox("?!")
        if bbox[2] - bbox[0] <= target_w:
            break
        fs -= 4
    f = ImageFont.truetype(FONT, fs)
    bbox = f.getbbox("?!")
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

    txt = Image.new("RGBA", (tw + fs // 2, th + fs // 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    d.text((fs // 4 - bbox[0], fs // 4 - bbox[1]), "?!", font=f, fill=color + (255,))

    txt = txt.rotate(TILT, resample=Image.BICUBIC, expand=True)

    # 회전하며 생긴 여백을 잘라 글리프 자체의 무게중심을 캔버스 가운데에 맞춘다
    pad = Image.new("RGBA", (txt.width + 2, txt.height + 2), (0, 0, 0, 0))
    pad.paste(txt, (1, 1))
    box = pad.split()[3].getbbox()
    if box:
        txt = pad.crop((box[0], box[1], box[2], box[3]))
        txt.putalpha(txt.split()[3])

    cx = (big - txt.width) // 2
    cy = (big - txt.height) // 2

    if shadow:
        sh = Image.new("RGBA", txt.size, (0, 0, 0, 0))
        sh.paste((40, 0, 16, 150), (0, 0), txt.split()[3])
        sh = sh.filter(ImageFilter.GaussianBlur(fs * 0.055))
        layer.alpha_composite(sh, (cx + int(fs * 0.035), cy + int(fs * 0.075)))
        # 살짝 아래쪽 입체감
        depth = Image.new("RGBA", txt.size, (0, 0, 0, 0))
        depth.paste((120, 20, 55, 120), (0, 0), txt.split()[3])
        layer.alpha_composite(depth, (cx, cy + int(fs * 0.028)))

    layer.alpha_composite(txt, (cx, cy))
    return layer.resize((size, size), Image.LANCZOS)


def master(size, shape):
    """shape: 'square'(둥근 사각) | 'circle' | 'none'(투명)"""
    big = size * SS
    bg = gradient(big).convert("RGBA")
    glyph = glyph_layer(big, 0.60 if shape != 'none' else 0.56)
    bg.alpha_composite(glyph)

    if shape == 'square':
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, big - 1, big - 1], radius=int(big * 0.22), fill=255)
        out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        out.paste(bg, (0, 0), mask)
    elif shape == 'circle':
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, big - 1, big - 1], fill=255)
        out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        out.paste(bg, (0, 0), mask)
    else:
        out = bg
    return out.resize((size, size), Image.LANCZOS)


def foreground(size):
    """어댑티브 아이콘 전경: 투명 배경 + 가운데 ?! (안전 영역 안)"""
    big = size * SS
    glyph = glyph_layer(big, 0.50)
    return glyph.resize((size, size), Image.LANCZOS)


def monochrome(size):
    big = size * SS
    glyph = glyph_layer(big, 0.50, shadow=False)
    px = glyph.load()
    for y in range(big):
        for x in range(big):
            r, g, b, a = px[x, y]
            px[x, y] = (255, 255, 255, a)
    return glyph.resize((size, size), Image.LANCZOS)


DENSITIES = {
    "mdpi": (48, 108),
    "hdpi": (72, 162),
    "xhdpi": (96, 216),
    "xxhdpi": (144, 324),
    "xxxhdpi": (192, 432),
}


def main():
    os.makedirs(os.path.join(RES, "mipmap-anydpi-v26"), exist_ok=True)
    for dens, (legacy, fg) in DENSITIES.items():
        d = os.path.join(RES, "mipmap-" + dens)
        os.makedirs(d, exist_ok=True)
        master(legacy, 'square').save(os.path.join(d, "ic_launcher.png"))
        master(legacy, 'circle').save(os.path.join(d, "ic_launcher_round.png"))
        foreground(fg).save(os.path.join(d, "ic_launcher_foreground.png"))
        monochrome(fg).save(os.path.join(d, "ic_launcher_monochrome.png"))
        print("mipmap-" + dens, legacy, fg)

    # 미리보기용 큰 이미지
    prev = os.path.join(HERE, "tools", "preview")
    os.makedirs(prev, exist_ok=True)
    master(512, 'square').save(os.path.join(prev, "preview_square.png"))
    master(512, 'circle').save(os.path.join(prev, "preview_round.png"))
    canvas = Image.new("RGBA", (512, 512), (26, 20, 38, 255))
    canvas.alpha_composite(foreground(364), (74, 74))
    canvas.save(os.path.join(prev, "preview_adaptive.png"))
    print("preview saved")


if __name__ == "__main__":
    main()
