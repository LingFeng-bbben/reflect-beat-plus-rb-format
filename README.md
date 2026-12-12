# REFLEC BEAT plus `.rb` 歌曲包：格式、解密与自制谱

一句话：**《REFLEC BEAT plus》的每一首歌是一个 `.rb` 文件。它本身是普通 ZIP，但每个条目又被一层自定义 64 位分组密码加密；解密后，谱面是 `RBFF` 二进制、音频是 AAC、图片是 PNG。**

这份文档回答三件事：

1. `.rb` 里到底有什么、怎么存；
2. 怎么把官方 `.rb` 解开、看懂谱面；
3. 怎么从零做一张能导入客户端游玩的 `.rb`。

---

## 目录

- [0. 能做什么](#0-能做什么)
- [1. 快速开始](#1-快速开始)
- [2. 一个 .rb 里有什么](#2-一个-rb-里有什么)
- [3. 容器层：ZIP](#3-容器层zip)
- [4. 条目层：信封](#4-条目层信封)
- [5. 加密层](#5-加密层)
- [6. RBFF 谱面](#6-rbff-谱面)
- [7. 其他条目](#7-其他条目)
- [8. 自制谱：从零打包](#8-自制谱从零打包)
- [9. 验证记录](#9-验证记录)
- [10. 常见问题](#10-常见问题)
- [附录 A：字段速查](#附录-a字段速查)
- [附录 B：术语](#附录-b术语)

---

## 0. 能做什么

| 想做的事 | 需要读的章节 |
| --- | --- |
| 把官方 `.rb` 解成谱面 / 音频 / 封面 | 1、3、4、5 |
| 看懂谱面里的音符、时间、颜色、长按、反射 | 6 |
| 修改谱面后重新打包 | 8 |
| 自己写工具（任意语言） | 3–6 的字节布局 |
| 排查「导入后不能玩 / 没声音 / 不显示」 | 8.4、10 |

一个重要的前提：`.rb` 是**资源包**，不是通用格式。客户端读取时有既定预期（条目名、音频编码、谱面版本），字节对不上就拒绝。

---

## 1. 快速开始

### 1.1 准备

- Windows + .NET Framework（自带 `csc.exe` 即可编译）
- 一个或多个 `.rb` 文件（放在同一目录）

### 1.2 编译解密器

仓库只提供 C# 源码，不含编译产物：

```powershell
csc /nologo /optimize+ /platform:x64 /out:RbDecrypt.exe `
    /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll `
    csharp\RbDecrypt.cs
```

### 1.3 解包

```powershell
RbDecrypt.exe <输入目录> <输出目录>
RbDecrypt.exe <输入目录> <输出目录> charts   # 只解谱面与 info
```

- 多线程；
- 自动按 `note_bas` 判断这首歌用 K1 还是 K2；
- 每首歌输出到 `<输出目录>/<歌名>/<条目><扩展名>`；
- 已存在 `note_bas.rbff` 的目录会跳过，可断点续跑。

### 1.4 你会得到什么

```
输出目录/500100000_チルノのパーフェクトさんすう教室/
├── info.plist       歌曲元数据（XML plist）
├── note_bas.rbff    BASIC 谱面
├── note_med.rbff    MEDIUM 谱面
├── note_har.rbff    HARD 谱面
├── bgm.m4a          完整音轨
├── pre.m4a          约 10 秒试听
├── artwork.png      封面（1x）
├── artwork2x.png    封面（2x）
├── title_b.png      曲名图（黑）
├── title_w.png      曲名图（白）
├── artist_b.png     作者图（黑）
└── artist_w.png     作者图（白）
```

---

### 1.5 合成示例（不含真实歌曲数据）

```bash
python samples/make_samples.py
```

生成 `samples/example_note_bas.rbff`（版本 13、BPM 150、时长 60000 ms、0 音符）和
`samples/example_info.plist`，用来验证自己的解析/序列化代码。

---

## 2. 一个 `.rb` 里有什么

`.rb` 是 ZIP，固定条目如下（多数 16 个，部分 17–22 个）：

| 条目 | 内容 | 解密后 |
| --- | --- | --- |
| `info` | 歌曲元数据 | XML plist |
| `note_bas` / `note_med` / `note_har` | 三个难度的谱面 | RBFF |
| `bgm` | 完整音轨 | M4A / AAC |
| `pre` | 10 秒试听 | M4A / AAC |
| `artwork` / `artwork2x` | 封面 1x / 2x | PNG |
| `title_b` / `title_w`（+2x） | 曲名图 黑 / 白 | PNG |
| `artist_b` / `artist_w`（+2x） | 作者图 黑 / 白 | PNG |

可选条目：

| 条目 | 含义 |
| --- | --- |
| `artwork_b` / `artwork_h` / `artwork_m`（+2x） | 按难度区分的封面 |
| `bgm_h` / `bgm_m` | 变体音轨 |
| `note_bas2` / `note_har2` | 第二套谱面变体 |

读取流程：

```
song.rb ──unzip──▶ 条目密文 ──解密──▶ 明文 ──按 magic 分流──▶ plist / RBFF / M4A / PNG
```

---

## 3. 容器层：ZIP

- 标准 ZIP，没有 ZIP 层加密、没有密码；文件名、目录、CRC、大小都明文可读。
- 压缩方式：整包 stored（method 0）或整包 deflate（method 8）。
- 条目内容另行加密（见第 4、5 节）。

所以用普通解压工具能列出条目名，但内容打开是乱码——这是正常现象。

---

## 4. 条目层：信封

每个条目（解密前）在 ZIP 里的内容长这样：

```
+----------------------+-----------+-----------+
| 密文   b 字节         | u32 BE a  | u32 BE b  |
+----------------------+-----------+-----------+
总长度 = b + 8
b = ceil(a / 8) * 8
a = 明文长度（解密后截断到 a 字节）
```

密文按 8 字节对齐，最后 8 字节是**明文长度标**（未加密）。

校验规则：

```
len >= 16
len % 8 == 0
b == len - 8
b == (a + 7) & ~7
```

补齐的 `b - a` 字节（0–7 字节）内容不被读取：原包里通常是残留数据，重新打包时填 0 即可。

---

## 5. 加密层

### 5.1 密钥

| 名称 | 字符串 | MD5（= Blowfish key） |
| --- | --- | --- |
| K1 | `Konami ReflecBeat For iOS.` | `8f26f67751ad5494153a6c98fa85fe1f` |
| K2 | `Konami ReflecBeatplus.` | `404bd8026bec6466e532dbf02d0de5e4` |

客户端里两把密钥都是混淆存储的，还原方式：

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

一个包只有一把密钥，不写在文件里；读的时候先试 K2，`note_bas` 解不出 `RBFF` 再换 K1。

### 5.2 自定义 Blowfish 变体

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

### 5.3 密钥扩展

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

### 5.4 解密模式

CBC 风格的链式异或：

```
prev = IV = E3 66 31 DA 2C 85 A0 64
for each 8-byte block C_i = (cl, cr):
    (lo, hi) = f(cl, cr)
    P_i = (prev_hi ^ hi, prev_lo ^ lo)
    prev = (cl, cr)
plaintext = 前 a 字节
```

### 5.5 写入方向

加密就是解密的逆运算：

```
prev = IV
for each 8-byte plaintext block (pl, pr):
    hi = pl ^ prev_hi
    lo = pr ^ prev_lo
    (cl, cr) = encrypt_block(lo, hi)      # 5.2 的 g 的逆
    output (cl, cr)
    prev = (cl, cr)
```

`encrypt_block` 是 `f` 的逆：先用 `P[1..0]` 还原 l/r，再按 `i = 2, 4, …, 16` 反向撤掉解密轮。

> 参考实现：`csharp/RbDecrypt.cs`。它只有解密方向，但把 `f` 换成逆运算即可加密。

---

## 6. RBFF 谱面

`note_*` 是二进制谱面，magic 为 `RBFF`。版本 11/13/14 常见（也支持 6/7/10–14/20），v14 基本都带 slide。

### 6.1 文件头

| 偏移 | 类型 | 含义 |
| --- | --- | --- |
| 0 | char[4] | `RBFF`（52 42 46 46） |
| 4 | u32 LE | 版本 |
| 8–15 | 0 | 保留 |
| 16 | f32 LE | 初始 BPM |
| 20 | i32 LE | 时长（毫秒） |
| 24–27 | 0 | 保留 |
| 28 | u16 | 音符总数（红 + 蓝） |
| 30 | u16 | BPM 变化数（高字节为 0） |
| 32 | u16 | 顶层音符数（无来源的 free 音符数） |
| 34 | u16 | 0 |
| 36 | u16 | slide 条件数；客户端按 i32 读取，38–39 须为 0 |
| 40–43 | 0 | 保留 |
| 44 | — | 音符记录区 |

说明：版本 < 8 的头更短；版本 ≥ 8 固定 44 字节头。

### 6.2 音符记录

从偏移 44 开始按顺序存放，记录变长，字段依次为：

| 字段 | 大小 | 说明 |
| --- | --- | --- |
| `startTime` | i32 | 起始时间 ms，有符号；负值是标准 32 位补码（如 −1029 为 `FB FB FF FF`） |
| `flyTime` | u32 | 飞行时间 ms；高 16 位为 0（只按 u16 读会让后续字段整体偏移 2 字节） |
| `number` | u16 | 音符序号，从 0 开始；`fromNote` / `reflectNote` 引用它 |
| `fromNote` | u16 | 来源音符序号；`0xFFFF` 表示无来源（free 音符） |
| `reflectNum` | u16 | 反射目标数 |
| `reflectNote[]` | u16 × N | 反射目标音符序号 |
| `sameTimeReflects` | u8 | 同帧反射数 |
| `color` | u8 | 0 = 红（1P），1 = 蓝（2P） |
| `isTop` | u8 | 上排音符标志，需与 `position` 0/1/2 搭配 |
| `type` | u8 | 0 普通 / 1 长按 / 2 slide |
| `longTime` | u16 | 长按长度 ms |
| `position` | u16 | 0–6 轨道 / `0xFFFF` 随机；`isTop` 时为上排三个判定点之一；VO 为入场方向；slide 为起始位置 |
| `voFlag` | u16 | VO 附加（2 / 0） |
| 保留 | 2 | 0 |
| `flags` | u8 | 位标志，见 6.3 |
| 保留 | 3 | 0 |
| 版本 20 专用 | 1 | beat 小数；其他版本写 0（该字节始终存在） |
| 保留 | 7 | 0 |
| `chain`（可选） | 12 | 仅 chain 音符：last u16、next u16、段序号 u8、0、time u16、4×0 |

单条记录长度 = `38 + 2 × reflectNum` 字节；chain 音符再加 12 字节。

### 6.3 `flags`：按位相加的标记

`flags` 是记录里的 1 个字节，后面紧跟 3 个保留 0 字节（按 u32 读时高 3 字节恒 0）。每一位独立，**值可以相加**：

```
0x10 | 0x04        = 0x14   # free + different lane（普通下落）
0x20 | 0x08 | 0x04 = 0x2C   # 有路径 + chain + different lane
0x20 | 0x10 | 0x04 = 0x34   # 反射源（free）
```

| 位 | 引擎名 | 确认方式 | 作用 |
| --- | --- | --- | --- |
| `0x10` | free | 结构验证 | 置位 ⇔ `fromNote = 0xFFFF`（无来源）；头部「顶层音符数」统计的就是这类 |
| `0x08` | chain | 结构验证 | 置位 ⇔ 记录后追加 12 字节 chain 块；解析和生成必须一致，否则整条记录错位 |
| `0x20` | has path | 结构验证 | 置位 ⇔ `reflectNum > 0`，记录里有 `reflectNote[]` |
| `0x04` | different lane | 统计验证 | 与「同时音符」强相关：有同时音符的音符里 99.2% 置位；置位者约 99% 有同时音符（通常是另一侧的镜像音符） |
| `0x01` | same lane | 统计验证 | 与「同侧同时音符」强相关：置位者 97.5% 有同侧同时音符；有同侧同时音符的音符几乎 100% 置位 |
| `0x02` | top+long+sim | 统计验证 | 只出现在 `0x01` 音符里（0.6–1.2%）；所在帧 100% 含上排音符，但帧内含长按的比例两个数据集不同（iOS 库 86%、安卓官谱合集 13%），所以它更准确的含义是「**同帧有上排音符**的组合标记」，不保证有长按 |

> 统计口径：约 76 万个音符（900 个谱面）。`0x01` 置位约 15.5 万，`0x02` 约 4.3 千，`0x04` 约 70.5 万。

三点注意：

1. `0x10`、`0x08`、`0x20` 是**结构性**的，必须和记录实际内容一致（有没有 `fromNote`、有没有 chain 块、
   有没有 `reflectNote[]`），写错会让后续记录全部错位。
2. `0x01` / `0x04` 本质上在标记**同时音符的分组**，客户端据此做相邻轨道分配：`0x04` 对应
   「这一帧有音符」（多数是另一侧的镜像），`0x01` 对应「同一侧这一帧还有别的音符」。
3. `sameTimeReflects` 是独立的 1 字节字段（记录里的 `sameTimeReflects`），不要和 `0x01` 混用。

常见组合（官方谱占比）：

| flags | 组成 | 含义 |
| --- | --- | ---: |
| `0x14` | free + different lane | 普通下落音符，15.6% |
| `0x04` | different lane | 有来源的派生音符，13.2% |
| `0x24` | path + different lane | 反射链中间级，11.1% |
| `0x0C` | chain + different lane | 普通 chain 成员，10.9% |
| `0x34` | path + free + different lane | 反射源（链首），7.9% |
| `0x15` | free + different lane + same lane | 普通音符 + 同轨标记，6.5% |
| `0x2C` | path + chain + different lane | 反射与 chain 叠加，6.3% |
| `0x05` | different lane + same lane | 派生音符 + 同轨标记，5.9% |
| `0x1C` | free + chain + different lane | chain 链首，5.9% |

写谱时的常用取值：

- 普通下落：`0x14`
- 反射源：`0x34`（或 `0x35`，多一个 `0x01`）
- 反射产物：`0x04`；继续反射时改 `0x24`
- chain 成员：链首 `0x1C`，中间/末尾 `0x0C`（或和反射叠加成 `0x2C`）

### 6.4 文件尾部

- **BPM 变化事件**：每条 36 字节
  `type=3` u8、0 u8、index u16、time i32、4×0、标记 3 u8、3×0、`float BPM`、16×0；
- **slide 条件表**：16 字节/条，位于文件末尾
  `number` u16、段 index u16、起始 lane u8、3×0、时间偏移 i32、`flyTime` u16、2×0；
- **版本 20**：额外 4 条 36 字节的 lane / fly-time 记录。

### 6.5 客户端会怎么处理这些字段

以下结论来自 4748 个官方谱面统计 + 自制测试谱在客户端的实机验证。

- **普通音符不存轨道**：客户端开局用 `NoteLaneTracker` 分配，种子来自 `rand()`，所以同一谱面每次落点不同；同侧同时、未指定轨道的音符会分到相邻轨道，不会重叠；不同侧各自独立。
- **`position` 的取值范围**：官方谱只出现 −1 和 0–6；**7–9 从未使用**（引擎里是 alternate target 的 route selector，非官方写法）。极少数谱面会用 −3 之类的哨兵值（安卓官谱合集里 1 个谱面共 8 个音符）。
- **上排判定点按需显示**：谱面只用到 `isTop` + `position = 0` 和 `2` 时，中间的 1 号圆点不显示。
- **VO（`voFlag = 2`）**：`position` 取 0–6，但音符不是垂直下落，而是从固定方向斜着入场；每局方向固定。官方谱里常作为反射的第二段，并常带 chain。
- **反射是一条链**：
  - 源音符 `flags` 含 `0x20`，`reflectNote[]` 指向目标序号；
  - 目标音符 `fromNote` = 源序号，常见 `0x04`，落在上排；**目标总是另一侧（颜色翻转）**——
    iOS 库 228 万个反射引用里只有 44 个同色，安卓官谱合集 119 万个引用里 0 个同色，可视为个例；
  - 目标自己再带 `0x20` + `reflectNote[]` 时会继续反射，形成 `0x34 → 0x24 → 0x24 → …` 的链，**只有多级链才会出现撞墙反弹**；单级只有「金色 → 上排」一跳。
- **Just Reflec** 需要手动命中金色音符的同时滑动，AUTO 不触发。
- **chain**：12 字节块是 `last u16、next u16、段序号 u8、0、time u16、4×0`；链成员共用轨道写在各自 `position` 里。第三个字节是链内段序号，不是轨道。
- **slide**：`type = 2` + 文件尾部的记录，实机可播放。

### 6.6 官方谱面里的实际用法

统计范围：1582 个歌曲包、4748 个谱面、4,132,130 个音符。

版本分布：v13 2927、v14 1682、v11 139；带 slide 的几乎都是 v14。

字段使用率：

| 字段 | 取值 | 占比 |
| --- | --- | ---: |
| `type` | 0 普通 | 91.5% |
| | 1 长按 | 7.5% |
| | 2 slide | 1.0% |
| `position` | `0xFFFF`（随机） | 63.6% |
| | 0 | 12.0% |
| | 2 | 9.6% |
| | 1 | 5.0% |
| | 6 / 4 / 3 / 5 | 2.9% / 2.9% / 2.1% / 1.8% |
| `isTop` | 1（上排） | 16.8%，只配 `position` 0/1/2 |
| `voFlag` | 2（VO） | 0.77% |
| `reflectNum` | > 0 | 34.5%（1 个 20.9%、2 个 9.4%、3 个 2.5%） |
| `fromNote` | 有值 | 55.3% |
| `chain` | 有 12 字节块 | 32.4% |

`flags` 常见值（覆盖 85% 以上音符）：

| flags | 位含义 | 占比 | 典型用途 |
| --- | --- | ---: | --- |
| `0x14` | free + 异轨 | 15.6% | 普通下落音符 |
| `0x04` | 异轨 | 13.2% | 有来源的派生音符 |
| `0x24` | 路径 + 异轨 | 11.1% | 反射链中间级 |
| `0x0C` | chain + 异轨 | 10.9% | 普通 chain 成员 |
| `0x34` | 路径 + free + 异轨 | 7.9% | 反射源 |
| `0x15` | free + 异轨 + 同侧同时 | 6.5% | 普通音符 + 同侧同时标记 |
| `0x2C` | 路径 + chain + 异轨 | 6.3% | 反射与 chain 叠加 |
| `0x05` | 异轨 + 同侧同时 | 5.9% | 派生音符 + 同侧同时标记 |
| `0x1C` | free + chain + 异轨 | 5.9% | 链首 chain 成员 |

典型组合：

| 用法 | 字段 |
| --- | --- |
| 普通下落 | `type=0, isTop=0, vo=0, reflectNum=0, fromNote=0xFFFF, flags=0x14` |
| 反射源 | `flags` 含 `0x20`（常见 `0x34`/`0x35`）+ `reflectNote[]` |
| 反射产物 | `fromNote` = 源序号，`flags` 常见 `0x04`/`0x24` |
| 上排音符 | `isTop=1` + `position` 0/1/2 |
| 长按 | `type=1` + `longTime` |
| VO | `voFlag=2` |
| chain | `flags & 0x08` + 12 字节块 |
| slide | `type=2` + 尾部 slide 记录 |

真实片段：

- 反射链（ICARUS）：`34(0x34, pts=51) → 51(0x24, fromNote=34, pts=66) → 66 …`
- 镜像 chain（100000752，366–377）：左右各两条同构链，lane 1 / lane 0 交替 105 ms，两侧同一时刻各出一条。
- slide（同谱 634）：`type=2, position=6, flags=0x14` + 6 条记录（lane 5→0，间隔 114 ms）。

另一份安卓官谱合集（`RB plus 官谱合集`：1146 个包、3443 个谱面、194 万音符）复核结果一致：
`position` 只出现 −1/0–6（另有 8 个 −3 哨兵）、`isTop` 只出现 0/1/2、反射目标 100% 反色、
`0x08/0x10/0x20` 与 chain 块/`fromNote`/`reflectNote[]` 一一对应、`0x01` 与同侧同时、
`0x04` 与任意同时音符的相关性都是 100%。唯一差异是 `0x02`：该集合里所在帧含长按的比例只有
13%（iOS 库为 86%），因此它只保证「同帧有上排音符」。

---

## 7. 其他条目

### 7.1 `info`

XML plist（UTF-8），描述这首歌的显示信息；选曲界面上的曲名、作者、难度数字、BPM 都来自这里。

完整示例（字段取自真实包）：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>ID</key>              <integer>500100000</integer>
  <key>Version</key>         <integer>2</integer>
  <key>MusicName</key>       <string>チルノのパーフェクトさんすう教室</string>
  <key>MusicNameHira</key>   <string>ちるののぱーふぇくとさんすうきょうしつ</string>
  <key>MusicNameRoman</key>  <string></string>
  <key>ArtistName</key>      <string>ARM(IOSYS)</string>
  <key>ArtistNameHira</key>  <string>えーあーるえむ</string>
  <key>ArtistNameRoman</key> <string></string>
  <key>Basic</key>           <integer>4</integer>
  <key>Medium</key>          <integer>8</integer>
  <key>Hard</key>            <integer>10</integer>
  <key>BpmMin</key>          <integer>175</integer>
  <key>BpmMax</key>          <integer>175</integer>
</dict>
</plist>
```

字段（1582 个官方包的实测情况）：

| Key | 类型 | 说明 | 实测 |
| --- | --- | --- | --- |
| `ID` | integer | 歌曲 ID | 100000694–600550061，1582 个包无重复；与文件名前缀一致 |
| `Version` | integer | info 格式版本 | 1578 个为 2，1 个为 4，3 个缺失 |
| `MusicName` | string | 显示曲名 | 必有 |
| `MusicNameHira` | string | 曲名读音（搜索/排序用） | 必有，通常平假名/片假名 |
| `MusicNameRoman` | string | 曲名罗马字 | 91% 为空字符串 |
| `ArtistName` | string | 显示作者 | 必有 |
| `ArtistNameHira` | string | 作者读音 | 仅 1 个为空 |
| `ArtistNameRoman` | string | 作者罗马字 | 91% 为空字符串 |
| `Basic` / `Medium` / `Hard` | integer | 三个难度的显示等级 | 1–15；Hard 常见 10–12 |
| `BpmMin` / `BpmMax` | integer | BPM 范围 | 88% 两者相等；12% 为变速曲（`min < max`） |
| `Options` | dict | 可选，声明存在的封面变体 | 31 个包有，键如 `artwork_h`、`artwork2x_b` |

使用要点：

- **`ID` 是主键**：客户端按它去重，同一个 ID 的包会覆盖旧记录；文件名 `<ID>_<曲名>.rb` 要一致。
- `MusicNameHira` / `MusicNameRoman` 为空时客户端回退到 `MusicName`；日文曲名一般给 Hira 读音，
  否则搜索「ひらがな」搜不到。
- `Basic/Medium/Hard` 只是显示数字，真正难度由 `note_bas/med/har` 里的谱面决定。
- 变速曲把最低/最高 BPM 分别写进 `BpmMin` / `BpmMax`；固定 BPM 两者相同。
- `Options` 里出现某个键，表示包里存在对应的封面条目（例如 `artwork_h` 表示 Hard 用单独封面）。
- 曲名/作者名若含 `&`、`<` 等 XML 特殊字符要转义，否则整首 `info` 解析失败。

### 7.2 `bgm` / `pre`

M4A（MP4 容器）里的 AAC：

```
ftyp mp42（compatible brands: mp41 / isom）
AAC-LC, 44.1 kHz, 2ch, ~128 kbps
pre ≈ 10 秒；bgm 为全曲
```

### 7.3 `artwork` / `title_*` / `artist_*`

PNG 图片；`2x` 为 @2x 分辨率。

---

## 8. 自制谱：从零打包

### 8.1 需要哪些条目

建议完全照官方来：16 个条目一个不少——

```
info, note_bas, note_med, note_har,
bgm, pre,
artwork, artwork2x,
title_b, title_b2x, title_w, title_w2x,
artist_b, artist_b2x, artist_w, artist_w2x
```

### 8.2 字段分工：哪些必须指定、哪些自动生成

**① 必须由人决定（谱面内容）**

| 信息 | 字段 | 说明 |
| --- | --- | --- |
| 音符时间 | `hitTime`（或 beat） | 决定节奏 |
| 颜色/阵营 | `color` | 0 = 1P 粉、1 = 2P 蓝 |
| 音符类型 | `type` | 0 普通 / 1 长按 / 2 slide |
| 长按长度 | `longTime` | 仅 `type=1` |
| 是否上排、哪个点 | `isTop` + `position` 0/1/2 | 上排三角音符 |
| 固定轨道（可选） | `position` 0–6 | 不给就是随机排轨 |
| 反射/撞墙关系 | `reflectNote[]` | 谁弹到谁、链有几级 |
| chain 分组与间隔 | `flags 0x08` + chain 块 | 哪几个音连成链 |
| slide 轨迹 | slide 记录 | 起始 lane、各段 lane 与时间 |
| 歌曲信息 | `info` | ID、曲名、作者、难度等级、BPM |
| 素材 | `bgm` / `pre`、图片 | 可用占位素材 |

**② 可以自动推导（工具计算）**

| 字段 | 推导方式 |
| --- | --- |
| `number` | 按输出顺序 0,1,2… |
| `startTime` | `hitTime − flyTime`（负值按补码写） |
| `flyTime` | 默认 2400 ms（官方最常见值），可统一配置 |
| `fromNote` | 反射目标写回源序号；普通音符写 `0xFFFF` |
| `reflectNum` | `reflectNote[]` 的长度 |
| `sameTimeReflects` | 由同帧反射数量统计 |
| `flags` | 由结构推导：free（0x10）、chain（0x08）、路径（0x20）、同侧同时（0x01）、有同时音符（0x04） |
| chain 块 | `last/next` 取链内相邻音符、段序号 0..n-1、`time` 取相邻 `hitTime` 差 |
| `voFlag` | 默认 0 |
| 版本 | 默认 13；含 slide 用 14 |
| 文件头 | 音符总数、顶层（free）数、BPM 变化数、slide 数、时长全部统计得出 |
| `info` 的 `Version` / Hira / Roman | `Version=2`；Hira/Roman 留空则客户端回退 |
| 16 个条目、补齐、加密、ZIP、文件名 | 工具全自动 |

**③ 必须校验的约束（写错会被客户端拒绝或整条记录错位）**

| 约束 | 原因 |
| --- | --- |
| `position` 只能 `0xFFFF` 或 0–6 | 7–9 官方不用，>6 非法 |
| `isTop=1` 时 `position` 只能 0/1/2 | 三个上排判定点 |
| 反射目标必须反色（`1 − 源.side`） | 官方谱里几乎 100% 反色 |
| `flags` 的 `0x08/0x10/0x20` 必须与记录内容一致 | 决定记录长度与字段偏移 |
| chain 的 `last/next` 互指、段序号递增 | 否则链不成立 |
| `bgm`/`pre` 为立体声 AAC-LC 44.1 kHz、mp42、无 edts/sgpd | 否则客户端解码失败 |

一句话：**人只给节奏、颜色、类型、位置、反射/链/滑动的连接关系，以及歌曲素材；其余字节、计数、flags、chain 块、加密打包全部由工具生成并校验。**

### 8.3 打包步骤

1. **做谱面**：按第 6 节生成 RBFF 字节。最小可用谱面 = 44 字节头 + 普通音符
   （`flags=0x14, position=0xFFFF, fromNote=0xFFFF, reflectNum=0, type=0`）。
2. **准备其他条目**：`info`（XML plist）、`bgm` / `pre`（m4a）、PNG 图片。
3. **逐条目加密**：先补齐到 8 字节（填 0），再按第 5 节加密，最后追加 `u32 BE a`、`u32 BE b`。
4. **ZIP**：用 stored（不压缩）打包，条目顺序无关。
5. **命名**：`<ID>_<曲名>.rb`，`ID` 与 `info` 里的 `ID` 一致。

### 8.4 音频兼容性（最容易踩的坑）

客户端用原生解码器解 `bgm` / `pre`，实验里下面这些特征会触发
`Audio decoder returned an empty clip`：

- 单声道；
- 带 edit list（`edts`/`elst`）或 `sgpd`/`sbgp` 的 m4a；
- 主 brand 不是 mp42 的封装。

（这三项是同时修正后才通过的，具体哪一项决定成败没有单独隔离；保守起见全部对齐官方包。）

建议直接对齐官方包：`ftyp mp42`（兼容 mp41/isom）、无 `edts`、无 `sgpd`/`sbgp`、
AAC-LC 44.1 kHz 立体声 128 kbps、2 字节 AudioSpecificConfig（`12 10`）。

### 8.5 打包后怎么验

1. 用本仓库解密器把新包解开，确认 16 个条目都有效；
2. 把 `.rb` 放进客户端导入目录，确认能识别、能进游戏、音符/音频正常；
3. 对照第 6 节的字段规则检查谱面（尤其是 `position` 不要大于 6）。

---

## 9. 验证记录

对多个歌曲包（K1、K2 均有覆盖）比较解密结果：

| 条目 | 结果 |
| --- | --- |
| `note_bas` / `note_med` / `note_har` | 与客户端解密结果逐字节一致 |
| `bgm` / `pre` | 逐字节一致 |
| `artwork2x`（封面） | 逐字节一致 |
| `info` | 逐字节一致（XML plist） |

从写入方向复核（2026-12，K1 / K2 均有覆盖）：

- 1582 个歌曲包里的 4748 个谱面：解析 → 按第 6 节重新序列化，**4748/4748 字节完全一致**；
- 加密：无补齐（`a == b`）的条目重加密后与原密文逐字节一致；有补齐的只有最后一个
  8 字节块不同（原包补齐字节非零）；
- 从零生成 16 条目的歌曲包，用本仓库解密器（未改源码）解出全部条目，类型与长度均正确；
- 该包导入客户端后可正常游玩：普通/长按/slide/反射/chain 均已实机验证。

---

## 10. 常见问题

**Q：解压出来是乱码？**
A：正常。ZIP 层没加密，但条目内容是密文，需要第 5 节的解密。

**Q：同一个包有的能解有的不能？**
A：包用 K1 或 K2，工具会先试 K2 再试 K1；如果都失败，检查条目长度是否满足第 4 节的校验。

**Q：谱面能解析但客户端不认？**
A：先看版本（6/7/10–14/20）、`position` 是否 ≤ 6、`type` 取值；再检查音符数/头字段是否一致。

**Q：导入后没声音 / 对战启动失败？**
A：基本是 `bgm`/`pre` 的 m4a 不符合第 8.4 节的要求。

**Q：为什么普通音符没有轨道字段？**
A：客户端运行时分配，见 6.5；想固定位置用 `position` 0–6（上排用 `isTop` + 0/1/2）。

---

## 附录 A：字段速查

音符号段顺序：

```
startTime(i32) flyTime(u32) number(u16) fromNote(u16) reflectNum(u16)
reflectNote[u16×N] sameTimeReflects(u8) color(u8) isTop(u8) type(u8)
longTime(u16) position(u16) voFlag(u16) reserved(2) flags(u8) reserved(3)
version20_beat(u8) reserved(7) [chain(12)]
```

`position`：

- 普通音符：0–6 固定轨道，`0xFFFF` 随机；
- 上排音符：0/1/2 对应三个圆形判定点；
- VO：0–6 入场方向；
- slide：起始位置。

`type`：0 普通 / 1 长按 / 2 slide。

`flags`：见 6.3。

---

## 附录 B：术语

| 词 | 含义 |
| --- | --- |
| `.rb` | 歌曲包（ZIP + 加密条目） |
| 条目（entry） | ZIP 里的一个文件，如 `note_bas` |
| 信封 | 条目在 ZIP 里的“密文 + a + b”结构 |
| RBFF | 谱面明文格式 |
| K1 / K2 | 两把 Blowfish 密钥 |
| free 音符 | `fromNote = 0xFFFF`，不依赖别的音符 |
| 派生音符 | `fromNote` 指向来源音符（反射产物等） |
| 上排音符 | 顶部圆形判定点上的三角音符 |
| VO | `voFlag=2` 的斜向入场音符 |
| chain | 同一轨道的连续音符链 |
| slide | 需要滑动的轨迹音符 |

---

仓库内容：

```
csharp/RbDecrypt.cs   解密器（C#）
keys/                 两把密钥的混淆数组
samples/              合成示例（不含真实歌曲数据）
README.md             本文
```
