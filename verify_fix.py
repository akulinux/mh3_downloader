import hashlib

AID = '1443962'

for idx in [1, 3, 4, 5, 9, 11, 13, 14, 15]:
    fname_ext = f'{idx:05d}.webp'
    fname_noext = f'{idx:05d}'
    
    md5_ext = hashlib.md5(f'{AID}{fname_ext}'.encode()).hexdigest()
    md5_noext = hashlib.md5(f'{AID}{fname_noext}'.encode()).hexdigest()
    
    n_ext = (ord(md5_ext[-1]) % 8) * 2 + 2
    n_noext = (ord(md5_noext[-1]) % 8) * 2 + 2
    
    status = 'BAD' if n_ext != n_noext else 'ok'
    print(f'{fname_ext}: N(with_ext)={n_ext}, N(no_ext)={n_noext}  {status}')

print()
print("Key test: user confirmed N=4 works for 001,004,005")
print("          user said 009,011,013 wrong with N=4 (should be N=2)")
print("          user said 014 has N=8")
print("          user said 015 has N=12")

# The correct N should be:
# 001: N=4 (works) ✓
# 004: N=4 (works) ✓ 
# 005: N=4 (works) ✓
# 009: N=2 (user said wrong with N=4) ✓
# 011: N=2 (user said wrong with N=4) ✓
# 013: N=2 (user said wrong with N=4) ✓
# 014: N=8 ✓
# 015: N=12 ✓
