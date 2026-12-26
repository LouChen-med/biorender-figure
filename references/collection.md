# 私有画布的采集与复核

登录网页后复用已有标签，不抢焦点，不另开前台 Chrome。公共检索使用插件或独立无头进程，不从浏览器取凭据。登录与验证码交给本人。若 Playwright 为配置过的唯一会话，用已有标签页；其他人正在编辑时不要切换他们的页面。示例搜索入口 https://www.biorender.com/library?q=Breast%20anterior 。公开图库会先显示默认结果，必须等结果标题、关键词、对应卡片及图片全部稳定。程序只记检索词、名称、干净链接、耗时和筛选结论；不记认证参数或窗口标题。

## 选择和落图

- 先查本地。搜索模板时使用 BioRender 插件的 search_biorender，sources 同时选 templates 和 files，每个批次用独立 searchSessionId。不同关键词可以并发，默认 8，遵守工具上限和响应限流。公开检索建议 4 个以内，遇到限流降速。不要批量抓取素材库。大模板先检查解剖主体、可复用组件和额外标签，不把检索命中当成精确匹配。
- [gallery.cjs](../scripts/gallery.cjs) 导出 checkFolder、createHere、verifyEditor、search、place，供 Playwright 的 page 对象调用。在用户已授权的私有画布操作中，读取本机 private.json 为 cfg，在对应的 gallery 标签打开 https://app.biorender.com/gallery/illustrations/folder/ 后接 cfg.folderId。先执行 await checkFolder(gallery,cfg)，再 await createHere(gallery,cfg,title)。新建前核对账号、专属文件夹、可见非共享状态、同名冲突。用户未明确要求编辑既有作品时，仅操作当次返回的 fileId。超时先检查目录，绝不重复创建。重开后若缺少面包屑，从精确私有目录核对实际文件 ID 和标题并经该目录重新进入，未能确认则不写。丢失账号、文件夹或作品身份立即停止。
- 在当前编辑器用 search(page,term) 获取候选。等查询切换完成，连续两次候选一致且缩略图非空。逐项对照选定的 id 和 label。place(page,cfg,fileId,id,label,x,y,width) 使用视口 CSS 像素中心坐标和 Transform 实际宽度单位。每次换画布后量取边界，保留至少 5% 边距。按格子宽和高同时限制等比缩放。缩放百分比不改变导出的像素。
- 新页使用 Add slide 按钮，确认右侧总页数增加且当前页正确。大模板使用 .library-template-thumbnail:visible 及 aria-label 精确名称，在新页原生拖放，核实同一文件、页次和模板名。优先按 Edit canvas 中接受的宽高扩大实际画布，再选择模板整体 Transform 等比适配。示例中宽 42 cm、高 35.56 cm，模板宽 15 英寸。上限、单位、形状按现场读数决定。模板外层解组一次后检查组合与蒙版，细胞膜溢出、文字错位时只撤销刚才的解组，保留必要的内层组合。
- 同一画布写入必须串行。等保存云图标完成，回原目录核对标题和作品地址。用缩略图编号和原页坐标建立组件索引，模板、子组件、适用层级分栏。只对有独立外部使用权的原图保存单独文件。BioRender 图标和模板在原生画布内组织，本地保存可复用链接和同一作品的成图。参考 [个人条款](https://www.biorender.com/individual-terms)、[机构条款](https://www.biorender.com/enterprise-terms) 与 [外部编辑及发表](https://help.biorender.com/hc/en-gb/articles/17605449206045-Publication-license-guidelines-Editing-your-figure-outside-of-BioRender)。不自动申请发表许可、提交公共模板或修改分享设置。