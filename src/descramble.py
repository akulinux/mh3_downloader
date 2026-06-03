"""
18comic 图片反扰乱模块

原理：服务端将原图在垂直方向（上下）切为 N 个矩形块，反转顺序拼接。
例如正常图从上到下是 [1][2][3][4]，下载到的乱序图是 [4][3][2][1]。
还原：将乱序图切成 N 个水平条带，反转顺序重新拼接即可。

分段数 N 由 get_num() 计算：
  N = (ord(md5(aid + basename)[-1]) % MOD) * 2 + 2
  MOD = 10 (268850 <= aid <= 421925) 或 MOD = 8 (aid >= 421926)
  basename = 文件名去扩展名，如 "00001"
"""
import hashlib
import io
import re
from PIL import Image


# 扰乱版本阈值
SCRAMBLE_220980 = 220980   # aid < 此值: 无扰乱（旧版）
SCRAMBLE_268850 = 268850   # 268850 <= aid <= 421925: MOD=10
SCRAMBLE_421926 = 421926   # aid >= 421926: MOD=8


def _basename(filename: str) -> str:
    """去除扩展名，如 '00001.webp' -> '00001'"""
    name = filename.rsplit('.', 1)[0] if '.' in filename else filename
    # 处理 'next_xxx' 格式：取最后一段
    if '_' in name and 'next' in name:
        name = name.rsplit('_', 1)[-1]
    # 去掉可能的前缀路径
    name = name.replace('\\', '/').rsplit('/', 1)[-1]
    return name


def get_segment_count(aid, filename: str) -> int:
    """
    计算图片被切分的条带数量（N 块）
    
    基于 JS get_num 函数的逆向：
      - aid < 220980: 无扰乱
      - aid >= 268850, aid <= 421925: N = (ord(md5[-1]) % 10) * 2 + 2
      - aid >= 421926: N = (ord(md5[-1]) % 8) * 2 + 2
    
    Args:
        aid: album_id (相册ID)，int或str均可
        filename: 图片文件名，如 "00001.webp"
    
    Returns:
        分段数 N，0 表示无需处理
    """
    aid = int(aid) if not isinstance(aid, int) else aid
    if aid < SCRAMBLE_220980:
        return 0
    if aid < SCRAMBLE_268850:
        return 10  # aid 在 220980-268849，旧版固定 10 段（待验证）

    name = _basename(filename)
    concat = str(aid) + name
    md5_hash = hashlib.md5(concat.encode()).hexdigest()
    char_code = ord(md5_hash[-1])

    if aid <= SCRAMBLE_421926 - 1:  # 268850 <= aid <= 421925
        n = char_code % 10
    else:  # aid >= 421926
        n = char_code % 8

    return n * 2 + 2


def descramble_image(image_data: bytes, aid: int, filename: str) -> bytes:
    """
    对乱序图片进行反扰乱：将图片水平切成 N 块，反转顺序拼接
    
    Args:
        image_data: 原始乱序图片的字节数据
        aid: album_id
        filename: 文件名（含扩展名，如 "00001.webp"）
    
    Returns:
        反扰乱后的图片字节数据（WebP格式）
    """
    num = get_segment_count(aid, filename)

    if num <= 1:
        return image_data  # 无需处理

    img = Image.open(io.BytesIO(image_data))
    width, height = img.size

    if height < num:
        return image_data  # 图片太小无法分段

    # 切成 N 个水平条带（从上到下）
    strip_h = height // num   # 每个标准条带高度
    rem = height % num         # 余数行 → 最后一个条带多分

    strips = []
    y = 0
    for i in range(num):
        h = strip_h + (rem if i == num - 1 else 0)  # 最后一段收容余数
        strips.append(img.crop((0, y, width, y + h)))
        y += h

    # 反转顺序
    strips.reverse()

    # 重新拼接
    dest = Image.new(img.mode, (width, height), (255, 255, 255))
    y = 0
    for strip in strips:
        h = strip.height
        dest.paste(strip, (0, y))
        y += h

    output = io.BytesIO()
    dest.save(output, format='WEBP', quality=95)
    return output.getvalue()


def descramble_and_save(image_data: bytes, aid: int, filename: str, output_path: str) -> bool:
    """反扰乱图片并保存到文件"""
    try:
        result = descramble_image(image_data, aid, filename)
        with open(output_path, 'wb') as f:
            f.write(result)
        return True
    except Exception as e:
        from src.utils import log
        log('ERROR', f'反扰乱失败 [{filename}]: {e}')
        return False
