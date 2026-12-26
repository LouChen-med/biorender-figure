# BioRender Figure

## 1. 主要功能

一个面向科研插图的 Codex Skill。可以只检索图标和模板，只提取指定素材，或将两步连起来。图标、人体和器官优先使用已有授权素材。用户要求绘图时再处理排版、文字、连接线和矢量备选。

| 想做什么 | 在 Codex 中直接输入 |
| --- | --- |
| 只检索 | `$biorender-figure 只检索乳腺癌脑转移的图标和模板。列出编号、名称、来源和预览，不新建画布，不导出。` |
| 只提取文件 | `$biorender-figure 只提取我上传的素材.pptx，保留原图和页码，标出还有图文组合的对象。` |
| 只提取已选项 | `$biorender-figure 只提取上次本地候选清单中的第 1 和第 3 项，给我原图，不重新搜索。` |
| 提取指定云端作品 | `$biorender-figure 从已绑定的个人目录里导入我指定的作品第 2、3 页，不改原件。` |
| 连续运行 | `$biorender-figure 检索并提取神经周围侵犯相关素材，先用本地原图，缺项才补采。` |

## 2. 文件树与说明

```text
biorender-figure/
├── SKILL.md                       Codex 调用入口和执行范围
├── agents/openai.yaml             技能名称与默认示例
├── references/
│   ├── run.md                     本地命令、批量导入、质检和演示
│   ├── collection.md              在线检索、私有文件夹与原生画布
│   └── catalog.html、offline.html  书签和离线图库空模板
└── scripts/
    ├── materials.py               本地 search 和 extract 两个独立命令
    ├── library.py、offline.py     目录配置、书签及本地索引
    ├── gallery.cjs                私有目录核验及原生编辑器操作
    ├── batch_parse.py             解析嵌入图片、原始页码及组合关系
    ├── batch_audit.py             比对计划、素材 ID 和未解组对象
    ├── import_*.ps1               PowerPoint 插件导入及核查
    ├── export_templates.ps1       解组模板副本与导出预览
    ├── ppt_assets.py、collect_icons.py  素材索引、选取和绑定
    ├── check_fidelity.py          对照原图和矢量渲染图
    ├── trace_*、vector_icons.py   描摹备选
    └── responder.py、save_ai.ps1  演示排版和 Illustrator 保存
```

## 3. 使用与阅读顺序

只查本地图库或只解析 PPTX / POTX 时，无需绑定账号。先看下面的安装和依赖说明，再选[独立命令](#独立命令)。需要操作个人云端时先绑定个人目录，详细步骤见[在线收集](references/collection.md)。批量处理和质检见[运行说明](references/run.md)。

公开仓库只包含工具和空白页面。每位使用者独立配置自己的目录。账号、画布、素材、检索记录和登录信息都留在本机。

### 安装与第一次运行

将仓库放到 Codex 的个人技能目录。以下示例使用 PowerShell 7，目标目录应为空或尚未创建。

```powershell
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$S = Join-Path $homeDir 'skills/biorender-figure'
git clone https://github.com/LouChen-med/biorender-figure.git $S
```

重新打开 Codex 会话，输入以下请求即可从本地开始。

> 使用 $biorender-figure 整理我指定的素材 PPT。先给我带页码、图名和用途的缩略图对照表。把确认的图标和模板按主题归档，保留原图，另存 SVG 描摹版。已有素材不要覆盖。

| 任务 | 所需环境 |
| --- | --- |
| 书签检索、目录绑定 | Python 3.9 或更高版本 |
| PPTX 索引、原图提取、离线图库 | Python 和 Pillow 9.1 或更高版本 |
| SVG 描摹备选 | 另需 NumPy、OpenCV |
| 模板解组与 PNG 导出 | Windows、PowerShell 7、桌面版 PowerPoint |
| 云端编辑与导入 | 本人授权的 BioRender 会话、可用的 Playwright 页面、已登录的 PowerPoint 加载项 |
| 生成原生 AI 文件 | Windows 桌面版 Adobe Illustrator，支持 COM 自动化 |

已有本地文件时，可以完全离线建库。使用云端前先在 BioRender Gallery 建好个人专用文件夹，确认它归本人所有且没有共享标记。请在浏览器和 PowerPoint 插件里自行登录，勿将密码、验证码或 Cookie 交给脚本。

## 4. 代码运行顺序

### 独立命令

脚本在本地运行，不自动打开浏览器、PowerPoint 或 Illustrator。运行前把示例中的图库路径和文件路径换成自己的，选择已有 Conda 环境。请在包含现有 `tmp` 临时目录的工作目录下运行。

```powershell
$Conda = (Get-Command conda.exe).Source
$EnvName = 'base'
$M = Join-Path $S 'scripts/materials.py'
$Root = 'D:\Research\BioRenderLibrary'
$Deck = 'D:\Research\Materials.pptx'
```

**只检索**可查图库根目录的主清单、增量清单、离线图库 CSV 和书签。默认只打印结果。第二条例子用 `--save` 保存可交接的本地 JSON，不复制图片。未建本地索引时可先运行下文的 `offline.py`，或直接让 Codex 检索公开图库。

```powershell
& $Conda run -n $EnvName python -B $M search "metastasis" --kind 模板 --library $Root
& $Conda run -n $EnvName python -B $M search "线粒体" --library $Root --save .\tmp\hits.json
```

PowerShell 7 管道若显示中文乱码，可将命令中的 `run -n base python -B` 改为 `run --no-capture-output -n base python -X utf8 -B`。保存的候选清单使用 UTF-8。

**只提取**时按来源任选一条。`--deck` 直接读取 PPTX / POTX，跳过图库检索。`--id` 使用本地索引的唯一编号或素材 ID，先将 `$Id` 换成自己的编号。`--plan` 接上次保存的本地结果，`--pick` 取从 1 开始的序号。

```powershell
& $Conda run -n $EnvName python -B $M extract .\tmp\parts --deck $Deck
$Id = Read-Host '本地唯一编号或素材 ID'
& $Conda run -n $EnvName python -B $M extract .\tmp\single --id $Id --library $Root
& $Conda run -n $EnvName python -B $M extract .\tmp\picked --library $Root --plan .\tmp\hits.json --pick 1 3
```

- 各次输出目录要用新名称。文稿解析输出 `parse_items.json` 和 `parse_media/`，适用于含 Pillow 可读内嵌图片的幻灯片。扁平图不会自动变回独立图层。图文组合和嵌套对象另查[逐页核查](references/run.md#逐页核查)。
- 从本地图库提取时，默认复制原图并记录 `selection.json`。可选 `--format hd`、`svg`、`ai` 或 `potx` 以取出已有对应版本。遇重号请按候选序号选取。空的 `original` 是书签线索，无法当作已下载的原图。
- 在线只检索与只提取由 Codex 根据 [Skill 入口](SKILL.md) 调用可用的 BioRender 检索工具或已授权的浏览器和插件。上面的本地命令不会登录或请求网络。

### 设置私有仓库

先把下列变量换成本人的真实路径。使用现有的 Conda 环境。执行示例前应已有项目临时目录 `tmp`。

```powershell
$Conda = (Get-Command conda.exe).Source
$EnvName = 'base'
$Root = 'D:\Research\BioRenderLibrary'
$Deck = 'D:\Research\Materials.pptx'
$Stage = '.\tmp\figure-batch-01'
$FolderURL = Read-Host '个人 Gallery 文件夹的完整 URL'
$Folder = Read-Host '文件夹名'
$Owner = Read-Host '本人在 BioRender 的显示名'
& $Conda run -n $EnvName python -B "$S/scripts/library.py" setup $FolderURL $Folder $Owner $Root
```

`setup` 在技能目录独占创建 `private.json`。它记录目录配置，实际云端写入前还要核对当前账号、文件夹 ID、路径及私有状态。跨账号分享时请直接提供 GitHub 地址，避免复制已配置的个人目录。

### 从素材 PPT 建库

#### 先看图，再选择

```powershell
& $Conda run -n $EnvName python -B "$S/scripts/ppt_assets.py" index $Deck .\tmp\selection
```

打开 `tmp/selection.html` 看缩略图。在 `selection.json` 中查对应素材的 `media` 路径和 `uses` 页码。相同的 PNG 可能在多处出现。要先核对视角、结构和标注，不能只按文件名或颜色认定细胞亚型。

在 `tmp/icons.csv` 写入图标清单。以下路径和数字仅作格式示例。请按实际索引替换，页码从 1 开始。

```csv
category,title,media,page
神经与突触,星形胶质细胞,ppt/media/image1.png,2
免疫与治疗,T 细胞,ppt/media/image2.png|ppt/media/image3.png,3
```

在 `tmp/templates.csv` 选择要保留的整页。

```csv
page,category,title
4,乳腺与肿瘤,乳腺癌脑转移
```

#### 导出到新批次

```powershell
& $Conda run -n $EnvName python -B "$S/scripts/collect_icons.py" $Deck .\tmp\icons.csv $Stage
& "$S/scripts/export_templates.ps1" -Source $Deck -Plan .\tmp\templates.csv -Output $Stage
& $Conda run -n $EnvName python -B "$S/scripts/vector_icons.py" $Stage --colors 24 --jobs 6
& $Conda run -n $EnvName python -B "$S/scripts/offline.py" $Stage --components
```

单图保留原文件。多图按对应页中的位置与叠放顺序合成透明 PNG，同步保留零件。若同一页多次复用所选媒体，脚本会选中该页的全部引用。复杂裁剪、旋转和嵌套组合需先检查。自动描摹可能改变渐变和细线，后续绘图默认优先原图。

模板脚本在隐藏的 PowerPoint 副本中解组普通组合。每页生成一份 POTX 和等比 PNG。POTX 可作为新演示文稿的起点，独立对象可继续移动。单张扁平位图内部的对象仍然不可直接拆开。`--components` 会另存允许独立留存的模板内嵌图片，不需要时可以省略。

#### 本地目录与复用

```text
素材总库/
├── 图标/免疫与治疗/T 细胞/
│   ├── T 细胞.url                  原图详情链接，按已核实来源添加
│   ├── T 细胞.png                  默认复用的图片
│   ├── 组件/                       构成图标的各图层
│   └── 矢量化/                     带原图指纹的 SVG 描摹副本
├── 模板/乳腺与肿瘤/
│   ├── 乳腺癌脑转移.potx           可编辑的单页模板
│   ├── 乳腺癌脑转移.png            整页预览
│   └── 乳腺癌脑转移 · 组件/         原始图片组件
├── 独立图库.html                   离线检索、预览与打开原图
└── 独立图库.csv                    图片路径、尺寸和校验值
```

将已核实的同名 BioRender 网址快捷方式放在原图旁。只有整图出处时用“来源 · 模板名称.url”，不要伪装成单个图标的原始详情页。作品和检索链接随分类保存。验收后让 Codex 把新文件合并至总库，重复文件按内容去重，禁止覆盖旧稿。合并完成后用新的索引名更新视图。

```powershell
& $Conda run -n $EnvName python -B "$S/scripts/offline.py" $Root --name 图库02
```

### 从云端收集或继续绘图

- 先把现有素材和模板与参考图对照，列出缺项。需要补充时在已绑定的个人目录新建一份多页作品，每页放 8 至 10 个图标或一张大模板。
- 网页助手需要传入当前已授权的 Playwright 页面，页面结构、插件语言和按钮名称会影响自动化。详见[收集方法](references/collection.md)。
- PowerPoint 插件需要交互式桌面，使用 `import_check.ps1 -Figure $Title -ExpectedSlides $N -KeepForIndex` 可在一次导入后保留临时稿，返回值的 `.Path` 可直接用于索引。默认验证后清理本次临时稿。多页和多选以插件实测为准。
- 按[执行说明](references/run.md)用 `ppt_assets.py bind` 把原图嵌入排版稿，使用 `save_ai.ps1` 通过 Illustrator 生成真正的 AI 文件。SVG 中嵌入的位图保留原始像素。需要可编辑轮廓时另用描摹版。

### 演示 · 复现 Responder 插图

示例将脊髓与背根神经节放在左上，正面乳腺和病灶放在左下，患者定位图放在右侧。图中保留两枚 DC、四枚 T 细胞、两枚 NK 细胞，以及 Rimegepant 和 anti-PD-1 标记。这个例子展示版面复现，不能用来推断药物疗效或患者结局。

> 用 $biorender-figure 复现 Responder。先按下表从我的图库找素材，核对乳腺为正面、神经节朝右、定位点在画面左侧胸部。列出缺项，保留原图。运行 responder.py，检查标签和神经末端的阻断标记，再保存可编辑的 SVG 与 AI。

将自己的透明 PNG 放在计划文件旁，或把文件名替换成相对于计划文件的路径。保存 UTF-8 格式的 `tmp/responder.csv`。

```csv
role,file
DRG,脊髓横断面与右侧背根神经节.png
Breast_anterior,正面乳腺.png
Patient,女性上身正面.png
Breast_tumor,乳腺病灶.png
DC,树突状细胞.png
T_cell,T细胞.png
NK_cell,NK细胞.png
Rimegepant_symbol,胶囊.png
Antibody,抗体.png
```

```powershell
& $Conda run -n $EnvName python -B "$S/scripts/responder.py" .\tmp\responder.csv .\tmp\Responder.svg
& "$S/scripts/save_ai.ps1" -Svg .\tmp\Responder.svg -StageDir .\tmp
```

脚本按 672 × 504 pt 排版，原图嵌入 SVG，七处文字、定位点和连线可编辑。可用 `DC_1`、`DC_2`、`T_cell_1` 至 `T_cell_4`、`NK_cell_1` 和 `NK_cell_2` 单独指定不同版本。原稿拆成四层的脊髓可用 `DRG_19` 至 `DRG_16` 取代 `DRG`。有自己的矢量抗体路径时，给第一条命令追加 `--antibody-source 原稿.svg`，只读取 ID 以 `Anti-PD-1_` 开头的独立路径。请核对自己的素材与示例的视角和比例。

### 使用边界

仅处理自己有权保存、拆分、编辑和复用的材料。授权范围请核对自己的 [BioRender 使用协议](https://www.biorender.com/individual-terms) 和[机构协议](https://www.biorender.com/enterprise-terms)。对只允许整体使用的作品，记录链接和页内位置即可。发布前核对图形准确性、引用和许可。项目不附带第三方素材或任何授权。
