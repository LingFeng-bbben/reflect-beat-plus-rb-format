# iOS Reflect Beat plus `.rb` 歌曲包格式与解密

本文只讨论 iOS 版 **Reflect Beat plus** 使用的 `.rb` 歌曲包：ZIP 容器、条目信封、
加密层、RBFF 谱面格式，以及可复现的解密实现。

- 每个歌曲包是一个普通 ZIP；
- 每个条目内部有一层自定义 64 位分组密码；
- 谱面明文是 `RBFF` 二进制；
- 客户端中存在两把 Blowfish 密钥（K1 / K2），不同歌曲包会使用其中一把。

---

## 1. 容器：普通 ZIP

`.rb` 是一个标准 ZIP（没有 ZIP 层加密、没有密码）：文件名、目录、CRC、大小都明文。

- 每个包通常 16 个条目，部分歌曲 17–22 个；
- 压缩方式：整包 stored（method 0）或整包 deflate（method 8）；
- 条目内容另行加密（见第 3 节）。

固定条目：

| 条目 | 内容 | 解密后 |
| --- | --- | --- |
| `info` | 歌曲元数据 | XML plist |
| `note_bas` | BASIC 谱面 | RBFF |
| `note_med` | MEDIUM 谱面 | RBFF |
| `note_har` | HARD 谱面 | RBFF |
| `bgm` | 完整音轨 | M4A / AAC |
| `pre` | 10 秒试听 | M4A / AAC |
| `artwork` / `artwork2x` | 封面（1x / 2x） | PNG |
| `title_b` / `title_w`（+2x） | 曲名图（黑 / 白） | PNG |
| `artist_b` / `artist_w`（+2x） | 作者图（黑 / 白） | PNG |

可选条目：

| 条目 | 含义 |
| --- | --- |
| `artwork_b` / `artwork_h` / `artwork_m`（+2x） | 按难度区分的封面 |
| `bgm_h` / `bgm_m` | 变体音轨 |
| `note_bas2` / `note_har2` | 第二套谱面变体 |

---

## 2. 条目信封

每个条目（解密前）的结构：

```
+----------------------+-----------+-----------+
| 密文   b 字节         | u32 BE a  | u32 BE b  |
+----------------------+-----------+-----------+
总长度 = b + 8
b = ceil(a / 8) * 8
a = 明文长度（解密后截断到 a 字节）
```

密文按 8 字节对齐，尾部 8 字节是**明文**长度标（未加密）。

示例（合成数据）：

| 条目 | 存储长度 | a | b | 补齐 |
| --- | ---: | ---: | ---: | ---: |
| `info` | 520 | 507 | 512 | 5 |
| `note_bas` | 4104 | 4096 | 4096 | 0 |
| `note_med` | 8200 | 8186 | 8192 | 6 |
| `note_har` | 12296 | 12288 | 12288 | 0 |
| `bgm` | 1048592 | 1048578 | 1048584 | 6 |
| `pre` | 65544 | 65536 | 65536 | 0 |
| `artwork` | 8208 | 8193 | 8200 | 7 |

校验规则：

```
len >= 16
len % 8 == 0
b == len - 8
b == (a + 7) & ~7
```

---

## 3. 加密层

### 3.1 密钥

| 名称 | 字符串 | MD5（= Blowfish key） |
| --- | --- | --- |
| K1 | `Konami ReflecBeat For iOS.` | `8f26f67751ad5494153a6c98fa85fe1f` |
| K2 | `Konami ReflecBeatplus.` | `404bd8026bec6466e532dbf02d0de5e4` |

两把密钥在客户端中都是**混淆存储**的，还原方式：

```
key[i] = (obfuscated[i] + i) & 0xFF     -> ASCII 字符串
MD5(ASCII)                              -> 16 字节 Blowfish key
```

混淆数组：

```
K1 (26 字节):
  4B 6E 6C 5E 69 64 1A 4B 5D 5D 62 5A 57 35 57 52
  64 0F 34 5C 5E 0B 53 38 3B 15

K2 (22 字节):
  4B 6E 6C 5E 69 64 1A 4B 5D 5D 62 5A 57 35 57 52
  64 5F 5A 62 5F 19
```

### 3.2 自定义 Blowfish 变体

P/S 常量（1042 个 u32）是标准 Blowfish 的表，但轮函数与轮序经过修改：

```
F(x) = (S0[(x>>24)&0xFF] + S1[(x>>16)&0xFF]) ^
       (S2[(x>>8)&0xFF]  + S3[x&0xFF])          (mod 2^32)

g(l, r)   # 加密方向
    for i = 0, 2, 4, ..., 14:
        l ^= P[i]
        r ^= F(l)
        r ^= P[i+1]
        l ^= F(r)
    return (P[16]^l, P[17]^r)        # (lo, hi)

f(l, r)   # 解密方向（P 倒序）
    for i = 16, 14, ..., 2:
        l ^= P[i+1]
        r ^= F(l)
        r ^= P[i]
        l ^= F(r)
    return (P[1]^l, P[0]^r)          # (lo, hi)
```

与标准 Blowfish 的差异：

1. `F` 是 `(S0+S1) ^ (S2+S3)`，不是 `((S0+S1)^S2)+S3`；
2. `g/f` 以 P 数组成对推进，而不是单轮加交换；
3. 64 位返回值是 `(hi << 32) | lo`，其中 `hi = P[17]^r` / `P[0]^r`；
4. 密钥扩展写回 P/S 时把 `(hi, lo)` 交换存储：`P[i] = hi, P[i+1] = lo`。

### 3.3 密钥扩展

```
P[0..17] = 标准 P 常量
key_word[i] = 大端读取 key[4i .. 4i+4]（不足补 0，循环使用）
P[i] ^= key_word[i % n]

l = r = 0
for i = 0, 2, ..., 16:
    (lo, hi) = g(l, r)
    P[i] = hi; P[i+1] = lo
    (l, r) = (hi, lo)

for each S-box:
    for i = 0, 2, ..., 254:
        (lo, hi) = g(l, r)
        S[i] = hi; S[i+1] = lo
        (l, r) = (hi, lo)
```

### 3.4 解密模式

CBC 风格的链式异或：

```
prev = IV = E3 66 31 DA 2C 85 A0 64
for each 8-byte block C_i = (cl, cr):
    (lo, hi) = f(cl, cr)
    P_i = (prev_hi ^ hi, prev_lo ^ lo)
    prev = (cl, cr)
plaintext = 前 a 字节
```

### 3.5 参考实现

- `csharp/RbDecrypt.cs`：完整实现（含密钥扩展、解密、批量处理）。

---

## 4. RBFF 谱面格式

`note_*` 是二进制谱面，magic 为 `RBFF`。

### 4.1 文件头

| 偏移 | 类型 | 含义 |
| --- | --- | --- |
| 0 | char[4] | `RBFF`（52 42 46 46） |
| 4 | u32 LE | 版本：6 / 7、10–14、20 |
| 8–15 | 0 | 保留 |
| 16 | f32 LE | 初始 BPM |
| 20 | 3×u8 | 时长（毫秒，LE 24 位） |
| 23 | u8 | 保留 |
| 24–27 | 0 | 保留 |
| 28 | u16 | 音符总数（红 + 蓝） |
| 30 | u8 | BPM 变化数 |
| 31 | u8 | 0 |
| 32 | u16 | 顶层音符数（fromNote < 1） |
| 34 | u16 | 0 |
| 36 | u16 | slide 条件数 |
| 38–43 | 0 | 保留 |
| 44 | — | 音符记录区 |

说明：版本 < 8 的头更短；版本 ≥ 8 固定 44 字节头。

示例（合成数据）：

| 谱面 | 版本 | BPM | 时长 | 音符 | BPM 变化 | 顶层 | slide |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| `note_bas`（示例） | 13 | 150.0 | 60000 ms | 0 | 0 | 0 | 0 |

### 4.2 音符记录

从偏移 44 开始按顺序存放，记录变长。字段依次为：

| 字段 | 大小 | 说明 |
| --- | --- | --- |
| `startTime` | 3 或 4 | 起始时间 ms；`0xFFFFFF` 表示负值（减 65536） |
| `flyTime` | u16 | 飞行时间 |
| `lane` | u16 | 轨道号（存 `num - 1`） |
| `fromNote` | u16 | 来源音符（存 `id - 1`，`0xFFFF` 表示无） |
| `reflectNum` | u16 | 反射目标数 |
| `reflectNote[]` | u16 × N | 反射目标 id |
| `sameTimeReflects` | u8 | 同帧反射数 |
| `color` | u8 | 0 = 红，1 = 蓝 |
| `isTop` | u8 | 是否 top 音符 |
| `type` | u8 | 0 普通 / 1 长按 / 2 slide |
| `longTime` | u16 | 长按长度 |
| `position` | u16 | top / VO / slide 起始位置 |
| `voFlag` | u16 | VO 附加（2 / 0） |
| 保留 | 2 | 0 |
| `flags` | u8 | 位标志：无 from、有 reflect、双侧、chain、top+long+sim 等 |
| 保留 | 3 | 0 |
| 版本 20 专用 | 1 | beat 小数；其他版本为 0 |
| 保留 | 7 | 0 |
| `chain`（可选） | 12 | 仅 chain 音符：last u16、next u16、position u16、time u16、4×0 |

### 4.3 文件尾部

- **BPM 变化事件**：每条 36 字节
  `type=3`、index u16、time 3 字节、3×0、标记 3、4×0、`float BPM`、16×0；
- **slide 条件表**：16 字节/条，位于文件末尾
  `note id u16`、段 index u16、起始 lane u8、3×0、时间偏移 3B、标志；
- **版本 20**：额外 4 条 36 字节的 lane / fly-time 记录。

---

## 5. 其他条目

### 5.1 `info`

XML plist，常用键：

```
ID, Version, MusicName, MusicNameHira, MusicNameRoman,
ArtistName, ArtistNameHira, ArtistNameRoman,
Basic, Medium, Hard, BpmMin, BpmMax
```

### 5.2 `bgm` / `pre`

M4A（MP4）容器里的 AAC：

```
ftyp mp42 / M4A
AAC-LC, 44.1 kHz, 2ch, ~128 kbps
pre ≈ 10 秒；bgm 为全曲
```

### 5.3 `artwork` / `title_*` / `artist_*`

PNG 图片；`2x` 为 @2x 分辨率。

---

## 6. 工具

仓库只提供 C# 源码，不包含编译产物。

### 6.1 编译

Windows 自带 .NET Framework 编译器：

```powershell
csc /nologo /optimize+ /platform:x64 /out:RbDecrypt.exe `
    /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll `
    csharp\RbDecrypt.cs
```

### 6.2 使用

```powershell
RbDecrypt.exe <输入目录> <输出目录>
RbDecrypt.exe <输入目录> <输出目录> charts   # 只解谱面与 info
```

- 多线程；
- 自动按 `note_bas` 判断 K1 / K2；
- 每首歌输出到 `<输出目录>/<歌名>/<条目><扩展名>`；
- 已存在 `note_bas.rbff` 的目录会跳过，可断点续跑。

### 6.3 合成示例

```bash
python samples/make_samples.py
```

生成 `samples/example_note_bas.rbff` 与 `samples/example_info.plist`（纯合成数据）。

---

## 7. 验证

对多个歌曲包（K1、K2 均有覆盖）比较解密结果：

| 条目 | 结果 |
| --- | --- |
| `note_bas` / `note_med` / `note_har` | 与客户端解密结果逐字节一致 |
| `bgm` / `pre` | 逐字节一致 |
| `artwork2x`（封面） | 逐字节一致 |
| `info` | 逐字节一致（XML plist） |

---

## 8. 备注

- ZIP 层没有加密，普通解压工具能列出条目，但条目内容是密文；
- 8 字节对齐、无 ECB 重复块，是自定义 64 位分组密码的典型特征；
- 版本 20 多 4 条 lane 记录与 beat 字节，解析时需单独处理；
- 部分歌曲有 `note_bas2` / `note_har2`、`artwork_b/h/m` 等额外条目。
