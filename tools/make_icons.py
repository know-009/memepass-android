"""밈패스 앱 아이콘 생성기.

물음표·느낌표를 살짝 기울인 "?!" 를 웜 오렌지→코랄 그라데이션 위에 올린다.
레거시 런처 아이콘(둥근 사각/원)과 Android 8+ 어댑티브 아이콘(전경 PNG + 그라데이션 배경)을
한 번에 만든다.

2026-12-10 (v1.0.1)
  · 글리프를 키웠다: 어댑티브 전경은 66dp 안전 영역을 꽉 채우는 크기, 레거시는 더 크게.
  · 그림자를 글리프 크기에 딱 맞는 캔버스에 그리면 블러가 캔버스 가장자리에서 잘려
    사각형 자국이 남았다. 이제 글리프보다 넉넉히 큰 캔버스에 그린 뒤 블러해서
    사각 테두리가 전혀 생기지 않는다.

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

# 글리프가 아이콘 캔버스에서 차지하는 세로 비율 (그림자 제외)
H_ADAPTIVE = 0.530  # 108dp 중 66dp 안전 영역을 꽉 채우는 크기 (원형 마스크에서도 잘리지 않게)
H_LEGACY = 0.665    # 런처가 원/둥근사각으로 잘라도 안전한 최대치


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


def build_glyph(color=(255, 255, 255)):
    """큰 크기로 '?!' 를 한 번만 그려 두고, 필요할 때 줄여 쓴다 (회전·여백 정리까지)."""
    fs = 1200
    f = ImageFont.truetype(FONT, fs)
    bbox = f.getbbox("?!")
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = fs // 2
    txt = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(txt).text((pad - bbox[0], pad - bbox[1]), "?!", font=f, fill=color + (255,))
    txt = txt.rotate(TILT, resample=Image.BICUBIC, expand=True)
    box = txt.split()[3].getbbox()
    return txt.crop(box)


GLYPH = build_glyph()


def glyph_layer(canvas, h_frac, color=(255, 255, 255), shadow=True):
    """투명 캔버스 가운데에 기울인 ?! 를 h_frac(세로 비율) 크기로 그린다.

    그림자는 글리프보다 4*블러 만큼 큰 캔버스에 그린 뒤 블러하므로,
    블러가 잘려 사각형 테두리 자국이 생기지 않는다.
    """
    big = canvas * SS
    gh = max(8, int(round(big * h_frac)))
    gw = max(8, int(round(gh * GLYPH.width / GLYPH.height)))
    txt = GLYPH.resize((gw, gh), Image.LANCZOS)

    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    cx = (big - gw) // 2
    cy = (big - gh) // 2
    alpha = txt.split()[3]

    if shadow:
        blur = max(2, int(round(gh * 0.045)))
        pad = blur * 4 + 4                     # 블러가 캔버스 밖으로 새지 않게

        def soft(mask_color, offset, blur_px):
            sh = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
            sh.paste(mask_color, (0, 0), alpha)
            buf = Image.new("RGBA", (gw + pad * 2, gh + pad * 2), (0, 0, 0, 0))
            buf.alpha_composite(sh, (pad, pad))
            buf = buf.filter(ImageFilter.GaussianBlur(blur_px))
            layer.alpha_composite(buf, (cx - pad + offset[0], cy - pad + offset[1]))

        # 아래로 퍼지는 부드러운 그림자
        soft((40, 0, 16, 150), (int(gw * 0.03), int(gh * 0.05)), blur)
        # 살짝 아래쪽 입체감 (블러 없이 진한 층)
        soft((120, 20, 55, 120), (0, int(gh * 0.022)), max(1, blur // 3))

    layer.alpha_composite(txt, (cx, cy))
    return layer.resize((canvas, canvas), Image.LANCZOS)


def master(size, shape):
    """shape: 'square'(둥근 사각) | 'circle' | 'none'(투명)"""
    big = size * SS
    bg = gradient(big).convert("RGBA")
    bg.alpha_composite(glyph_layer(big, H_LEGACY))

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
    """어댑티브 아이콘 전경: 투명 배경 + 가운데 ?! (66dp 안전 영역)"""
    big = size * SS
    glyph = glyph_layer(big, H_ADAPTIVE)
    return glyph.resize((size, size), Image.LANCZOS)


def monochrome(size):
    big = size * SS
    glyph = glyph_layer(big, H_ADAPTIVE, shadow=False)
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
    # 런처가 보여 주는 모습(108dp 레이어 + 72dp 마스크)도 남겨 둔다
    N = 432
    comp = gradient(N).convert("RGBA")
    comp.alpha_composite(foreground(N))
    for kind, name in (("circle", "preview_mask_circle.png"), ("squircle", "preview_mask_squircle.png")):
        mask = Image.new("L", (N, N), 0)
        md = ImageDraw.Draw(mask)
        r = int(N * 72 / 108 / 2)
        if kind == "circle":
            md.ellipse([N / 2 - r, N / 2 - r, N / 2 + r, N / 2 + r], fill=255)
        else:
            side = int(N * 72 / 108)
            x0 = (N - side) // 2
            md.rounded_rectangle([x0, x0, x0 + side, x0 + side], radius=int(side * 0.32), fill=255)
        shot = Image.new("RGBA", (N, N), (235, 235, 240, 255))
        shot.paste(comp, (0, 0), mask)
        shot.convert("RGB").save(os.path.join(prev, name))
    print("preview saved")


if __name__ == "__main__":
    main()
