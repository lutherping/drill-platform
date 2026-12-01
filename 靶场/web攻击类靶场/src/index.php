<?php
$page = 'home';
$title = '云帆科技 · 以技术驱动业务增长';
include __DIR__ . '/includes/header.php';
?>

<section class="hero">
    <div class="container hero-inner">
        <div class="hero-copy">
            <span class="eyebrow">企业数字化服务专家</span>
            <h1>以技术驱动<br><em>业务的持续增长</em></h1>
            <p>从云原生架构到数据智能，我们帮助成长型企业构建安全、稳定、可扩展的数字化底座。</p>

            <div class="hero-actions">
                <a class="btn btn-primary" href="services.php">了解我们的服务</a>
                <a class="btn btn-ghost" href="contact.php">预约免费诊断</a>
            </div>

            <div class="hero-points">
                <span>15 年行业经验</span>
                <span>ISO 27001 认证</span>
                <span>7×24 小时响应</span>
            </div>
        </div>

        <div class="hero-panel" aria-hidden="true">
            <div class="panel-top">
                <span>业务运行概览</span>
                <span class="panel-live">● 实时</span>
            </div>
            <div class="panel-metric">
                <span class="metric-label">今日 API 请求</span>
                <strong>1,284,930</strong>
                <span class="metric-up">+12.4%</span>
            </div>
            <div class="panel-bars">
                <span style="--h:38%"></span>
                <span style="--h:52%"></span>
                <span style="--h:44%"></span>
                <span style="--h:66%"></span>
                <span style="--h:58%"></span>
                <span style="--h:74%"></span>
                <span style="--h:62%"></span>
                <span style="--h:86%"></span>
                <span style="--h:70%"></span>
                <span style="--h:92%"></span>
                <span style="--h:78%"></span>
                <span style="--h:96%"></span>
            </div>
            <div class="panel-rows">
                <div><span>API 可用性</span><b>99.98%</b></div>
                <div><span>平均响应时间</span><b>86 ms</b></div>
                <div><span>今日安全拦截</span><b>1,204 次</b></div>
            </div>
        </div>
    </div>
</section>

<section class="stats">
    <div class="container stats-grid">
        <div class="stat"><b>500+</b><span>服务企业客户</span></div>
        <div class="stat"><b>1,200+</b><span>成功交付项目</span></div>
        <div class="stat"><b>80+</b><span>资深技术专家</span></div>
        <div class="stat"><b>99.99%</b><span>平台服务可用性</span></div>
    </div>
</section>

<section class="section">
    <div class="container">
        <div class="section-head">
            <span class="section-tag">核心能力</span>
            <h2>一站式数字化服务能力</h2>
            <p>覆盖咨询规划、架构设计、开发交付与持续运营，帮助企业在复杂的技术环境中保持敏捷与稳健。</p>
        </div>

        <div class="service-grid">
            <article class="service-card">
                <div class="service-icon">
                    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17.5 19a4.5 4.5 0 0 0 .5-9 6 6 0 0 0-11.6-1A4 4 0 0 0 6 19h11.5Z"/></svg>
                </div>
                <h3>云原生架构</h3>
                <p>容器化改造、Kubernetes 集群规划与 CI/CD 流水线建设，让业务发布更轻、更快、更稳。</p>
                <a class="text-link" href="services.php">了解更多</a>
            </article>

            <article class="service-card">
                <div class="service-icon">
                    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5.5" rx="7.5" ry="3"/><path d="M4.5 5.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/><path d="M4.5 11.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/></svg>
                </div>
                <h3>数据平台建设</h3>
                <p>数据仓库、实时计算与 BI 可视化，打通数据孤岛，让经营决策建立在可信数据之上。</p>
                <a class="text-link" href="services.php">了解更多</a>
            </article>

            <article class="service-card">
                <div class="service-icon">
                    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 5 6v5.5c0 4.2 2.9 7.4 7 8.5 4.1-1.1 7-4.3 7-8.5V6l-7-3Z"/><path d="m9.2 11.8 2 2 3.8-4"/></svg>
                </div>
                <h3>网络安全服务</h3>
                <p>等保合规咨询、渗透测试与安全运营托管，以攻防视角持续发现并收敛业务风险。</p>
                <a class="text-link" href="services.php">了解更多</a>
            </article>

            <article class="service-card">
                <div class="service-icon">
                    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/></svg>
                </div>
                <h3>智能运维</h3>
                <p>全链路监控、自动化巡检与故障自愈，让运维从被动救火转向主动预防。</p>
                <a class="text-link" href="services.php">了解更多</a>
            </article>
        </div>
    </div>
</section>

<section class="section section-alt">
    <div class="container">
        <div class="section-head center">
            <span class="section-tag">服务流程</span>
            <h2>从诊断到交付的标准化路径</h2>
            <p>每个项目都由资深架构师带队，以可度量的里程碑推进，确保方案真正落地。</p>
        </div>

        <div class="process-grid">
            <div class="process-card">
                <h3>需求诊断</h3>
                <p>深入了解业务目标与现有系统，识别关键瓶颈与风险点。</p>
            </div>
            <div class="process-card">
                <h3>方案设计</h3>
                <p>输出架构方案、实施计划与验收标准，明确投入与收益。</p>
            </div>
            <div class="process-card">
                <h3>敏捷交付</h3>
                <p>小步快跑、持续集成，以两周为节奏交付可验证的成果。</p>
            </div>
            <div class="process-card">
                <h3>持续运营</h3>
                <p>7×24 小时监控与优化，陪伴业务长期稳定增长。</p>
            </div>
        </div>
    </div>
</section>

<section class="section">
    <div class="container">
        <div class="section-head">
            <span class="section-tag">新闻中心</span>
            <h2>了解云帆的最新动态</h2>
            <p>公司新闻、产品发布与行业洞察，持续分享我们在数字化实践中的思考。</p>
        </div>

        <div class="news-grid">
            <article class="news-card">
                <span class="news-cat">公司新闻</span>
                <h3>云帆科技通过 ISO 27001 信息安全管理体系认证</h3>
                <p>经过为期六个月的体系建设与审核，公司正式获得 ISO/IEC 27001 认证证书。</p>
                <span class="news-date">2026-11-18</span>
            </article>
            <article class="news-card">
                <span class="news-cat">产品发布</span>
                <h3>新一代数据中台产品正式发布</h3>
                <p>新版本在实时计算、数据治理与可视化分析方面实现全面升级。</p>
                <span class="news-date">2026-11-05</span>
            </article>
            <article class="news-card">
                <span class="news-cat">行业活动</span>
                <h3>受邀出席 2026 华东数字化转型峰会</h3>
                <p>公司首席架构师将分享制造业数据平台建设的实践经验与踩坑总结。</p>
                <span class="news-date">2026-10-22</span>
            </article>
        </div>
    </div>
</section>

<section class="cta-band">
    <div class="container">
        <div class="cta-inner">
            <div>
                <h2>准备好开启数字化升级了吗？</h2>
                <p>预约一次免费的架构诊断，我们将在一个工作日内与您联系。</p>
            </div>
            <a class="btn btn-primary" href="contact.php">立即预约</a>
        </div>
    </div>
</section>

<?php include __DIR__ . '/includes/footer.php'; ?>
