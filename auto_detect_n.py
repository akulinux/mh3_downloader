"""
Auto-detect N for each scrambled image.
The descramble IS simple reverse (confirmed from JS).
We just need the right N per image.

Strategy: for each candidate N, compute seam smoothness at block boundaries.
If N is correct, block boundaries should be smooth (natural continuity).
If N is wrong, block boundaries will have visible seams.
"""
import os, io, sys
sys.path.insert(0, '.')
import numpy as np
from PIL import Image

SRC = 'temp/descrambled_batch'
OUT = 'temp/auto_n_test'
os.makedirs(OUT, exist_ok=True)

files = sorted([f for f in os.listdir(SRC) if f.startswith('scrambled_') and f.endswith('.webp')])

def descramble_with_n(raw_bytes, n):
    """Simple reverse with N blocks"""
    img = Image.open(io.BytesIO(raw_bytes)).convert('RGB')
    w, h = img.size
    arr = np.array(img)
    
    block_h = h // n
    remainder = h % n
    
    blocks = []
    pos = 0
    for i in range(n):
        bh = block_h + (1 if i == 0 else 0)  # first block gets remainder
        blocks.append(arr[pos:pos+bh])
        pos += bh
    
    # Reverse
    blocks.reverse()
    
    # Reassemble: first block (was last, now first) gets remainder
    result = np.zeros_like(arr)
    pos = 0
    for i, block in enumerate(blocks):
        bh = block.shape[0]
        result[pos:pos+bh] = block
        pos += bh
    
    return result

def score_seam(arr, n):
    """Score based on seam smoothness at N-1 boundaries. Lower is better (smoother seams)."""
    h = arr.shape[0]
    if n <= 1:
        return 0
    
    block_h = h // n
    remainder = h % n
    
    # Compute seam positions
    seams = []
    pos = 0
    for i in range(n):
        bh = block_h + (1 if i == 0 else 0)  # remember: first block gets remainder in dest too
        pos += bh
        if i < n - 1:
            seams.append(pos - 1)  # boundary row
    
    if not seams:
        return 0
    
    # Score: average pixel difference across seam
    total_diff = 0
    for seam_y in seams:
        if seam_y + 1 < h:
            diff = np.mean(np.abs(arr[seam_y].astype(float) - arr[seam_y + 1].astype(float)))
            total_diff += diff
    
    return total_diff / len(seams)

print("Auto-detecting N for each image...")
print(f"{'Idx':>4} {'BestN':>5} {'Score':>8} {'All scores':>40}")
print("-" * 70)

results = {}
for f in files:
    idx = int(f.split('_')[1].split('.')[0])
    path = os.path.join(SRC, f)
    with open(path, 'rb') as fh:
        raw = fh.read()
    
    img = Image.open(io.BytesIO(raw)).convert('RGB')
    h = img.size[1]
    
    # Try N=2 to 20
    scores = {}
    for n in range(2, min(21, h // 20)):  # at least 20px per block
        arr = descramble_with_n(raw, n)
        scores[n] = score_seam(arr, n)
    
    # Best N = lowest score
    sorted_n = sorted(scores.items(), key=lambda x: x[1])
    best_n, best_score = sorted_n[0]
    
    all_scores_str = ', '.join([f'N{n}={s:.1f}' for n, s in sorted_n[:6]])
    
    print(f"{idx:>4} {best_n:>5} {best_score:>8.2f} {all_scores_str}")
    results[idx] = (best_n, sorted_n[:5])
    
    # Save best result
    best_arr = descramble_with_n(raw, best_n)
    out_img = Image.fromarray(best_arr)
    out_img.save(os.path.join(OUT, f'{idx:03d}_N{best_n}.webp'))
    
    # Also save N=4 for comparison
    arr4 = descramble_with_n(raw, 4)
    Image.fromarray(arr4).save(os.path.join(OUT, f'{idx:03d}_N4.webp'))

print(f"\nSaved to {OUT}/")
print("Files: *_N{detected}.webp = auto-detected best N")
print("       *_N4.webp = N=4 for comparison")
