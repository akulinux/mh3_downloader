"""
自动检测N并找到正确排列
对每张乱序图，尝试不同的N值和排列，用接缝平滑度自动评分
"""
import os, io, hashlib
from PIL import Image
import numpy as np
import itertools

SRC = 'temp/descrambled_batch'
files = sorted([f for f in os.listdir(SRC) if f.startswith('scrambled_') and f.endswith('.webp')])

def seam_score(arr):
    """计算接缝平滑度分数（越低越好 = 越自然）"""
    # 检查图片顶部和底部边缘附近的像素连续性
    h, w = arr.shape[:2]
    if h < 4:
        return 0
    # 在图中部采样若干行，检查行间连续性
    diffs = []
    for y in [h//4, h//2, 3*h//4]:
        if y+1 < h:
            d = np.mean(np.abs(arr[y+1].astype(float) - arr[y].astype(float)))
            diffs.append(d)
    return np.mean(diffs)

def descramble_reverse(img_data, N):
    """N段反转"""
    img = Image.open(io.BytesIO(img_data)).convert('RGB')
    w, h = img.size
    if h < N or N <= 1:
        return img, img
    
    strip_h = h // N
    rem = h % N
    
    strips = []
    y = 0
    for i in range(N):
        sh = strip_h + (rem if i == N - 1 else 0)
        strips.append(img.crop((0, y, w, y + sh)))
        y += sh
    
    strips.reverse()
    
    dest = Image.new('RGB', (w, h), (255, 255, 255))
    y = 0
    for s in strips:
        dest.paste(s, (0, y))
        y += s.height
    
    return dest, img

def descramble_permutation(img_data, N, perm):
    """使用指定排列重组N段"""
    img = Image.open(io.BytesIO(img_data)).convert('RGB')
    w, h = img.size
    if h < N or N <= 1:
        return img
    
    strip_h = h // N
    rem = h % N
    
    # 先切成N段（从上到下）
    strips = []
    y = 0
    for i in range(N):
        sh = strip_h + (rem if i == N - 1 else 0)
        strips.append(img.crop((0, y, w, y + sh)))
        y += sh
    
    # 按perm排列
    dest = Image.new('RGB', (w, h), (255, 255, 255))
    y = 0
    for p in perm:
        s = strips[p]
        dest.paste(s, (0, y))
        y += s.height
    
    return dest

def try_all_N_reverse(img_data, max_N=20):
    """尝试N=2..max_N的反转，返回最佳N"""
    best_N, best_score = 1, float('inf')
    results = {}
    
    for N in range(2, max_N + 1):
        h = Image.open(io.BytesIO(img_data)).size[1]
        if h < N * 20:  # 最少每段20px
            continue
        dest, _ = descramble_reverse(img_data, N)
        score = seam_score(np.array(dest))
        results[N] = score
        if score < best_score:
            best_score = score
            best_N = N
    
    return best_N, best_score, results

def try_all_perms(img_data, N, top_k=5):
    """对给定的N，尝试所有排列，返回top_k最佳"""
    perms = list(itertools.permutations(range(N)))
    scored = []
    
    for perm in perms:
        try:
            dest = descramble_permutation(img_data, N, perm)
            score = seam_score(np.array(dest))
            scored.append((score, perm))
        except:
            pass
    
    scored.sort()
    return scored[:top_k]

# 主流程
for fname in files:
    idx = int(fname.split('_')[1].split('.')[0])
    path = os.path.join(SRC, fname)
    with open(path, 'rb') as f:
        raw = f.read()
    
    img = Image.open(io.BytesIO(raw))
    w, h = img.size
    
    print(f'\n[{"="*50}]')
    print(f'[{idx:03d}] {w}x{h} | size={len(raw)/1024:.0f}KB')
    
    # 先找最佳N（只用反转）
    best_N, best_score, all_scores = try_all_N_reverse(raw)
    
    # 显示top候选
    sorted_scores = sorted(all_scores.items(), key=lambda x: x[1])
    print(f'  Best N by reverse: N={best_N} score={best_score:.3f}')
    top_n_str = [(n, round(s, 2)) for n, s in sorted_scores[:6]]
    print(f'  Top N scores: {top_n_str}')
    
    # 对于最佳N，如果N<=6，尝试所有排列
    if best_N <= 6:
        top_perms = try_all_perms(raw, best_N)
        reverse_perm = tuple(range(best_N-1, -1, -1))
        reverse_rank = None
        for rank, (score, perm) in enumerate(top_perms):
            if perm == reverse_perm:
                reverse_rank = rank
                break
        
        print(f'  Best perms for N={best_N}:')
        for rank, (score, perm) in enumerate(top_perms[:5]):
            marker = ' <-- REVERSE' if perm == reverse_perm else ''
            print(f'    #{rank+1}: perm={list(perm)} score={score:.3f}{marker}')
        
        if reverse_rank and reverse_rank > 0:
            best_perm = top_perms[0][1]
            dest = descramble_permutation(raw, best_N, best_perm)
            out_path = f'temp/descrambled_batch/auto_{idx:03d}.webp'
            dest.save(out_path, 'WEBP', quality=95)
            print(f'  Saved best perm result: {out_path}')
        elif reverse_rank == 0:
            # Reverse is already best, save it
            dest, _ = descramble_reverse(raw, best_N)
            out_path = f'temp/descrambled_batch/auto_{idx:03d}.webp'
            dest.save(out_path, 'WEBP', quality=95)
            print(f'  Reverse is best, saved: {out_path}')

print('\nDone! Check temp/descrambled_batch/auto_*.webp')
