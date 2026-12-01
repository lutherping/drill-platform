<?php
$page = 'about';
$title = '关于我们 · 云帆科技';
include __DIR__ . '/includes/header.php';
?>

<section class="page-hero">
    <div class="container">
        <span class="eyebrow">关于云帆</span>
        <h1>用工程能力，让数字化真正落地</h1>
        <p>我们相信，好的技术方案不是堆砌名词，而是能在预算、节奏与风险之间找到平衡，持续为业务创造价值。</p>
    </div>
</section>

<section class="section">
    <div class="container about-grid">
        <div class="about-copy">
            <span class="section-tag">公司简介</span>
            <h2>十五年来，只做一件事</h2>
            <p>云帆科技成立于 2011 年，总部位于上海张江，是一家专注于企业数字化转型的技术服务公司。我们为制造、零售、金融与医疗行业客户提供云原生架构、数据平台、网络安全与智能运维服务。</p>
            <p>目前公司拥有 80 余名工程师，其中架构师与技术专家占比超过三分之一。我们坚持“方案可落地、交付可验证、运营可持续”的工程准则，已累计服务 500 余家企业客户。</p>

            <div class="value-grid" style="margin-top: 28px;">
                <div class="value-card">
                    <b>客户第一</b>
                    <span>以业务结果衡量技术价值，而不是以交付文档衡量项目成败。</span>
                </div>
                <div class="value-card">
                    <b>长期主义</b>
                    <span>拒绝短期堆砌，优先构建可维护、可演进的技术底座。</span>
                </div>
                <div class="value-card">
                    <b>安全为先</b>
                    <span>安全不是附加项，而是每一个架构决策的默认前提。</span>
                </div>
            </div>
        </div>

        <div class="timeline">
            <div class="timeline-item">
                <span class="year">2011</span>
                <b>公司成立</b>
                <span>于上海张江成立，聚焦企业级 Java 应用开发。</span>
            </div>
            <div class="timeline-item">
                <span class="year">2015</span>
                <b>进入云计算领域</b>
                <span>组建云架构团队，完成首个大型制造业上云项目。</span>
            </div>
            <div class="timeline-item">
                <span class="year">2019</span>
                <b>数据平台业务上线</b>
                <span>发布自研数据中台解决方案，服务客户突破 200 家。</span>
            </div>
            <div class="timeline-item">
                <span class="year">2022</span>
                <b>安全服务能力成型</b>
                <span>获得信息安全服务资质，成立红蓝对抗实验室。</span>
            </div>
            <div class="timeline-item">
                <span class="year">2026</span>
                <b>通过 ISO 27001 认证</b>
                <span>信息安全管理体系全面达标，服务客户超过 500 家。</span>
            </div>
        </div>
    </div>
</section>

<section class="section section-alt">
    <div class="container">
        <div class="section-head center">
            <span class="section-tag">我们的优势</span>
            <h2>为什么选择云帆科技</h2>
            <p>既懂技术，也懂业务；既能设计，也能落地。</p>
        </div>
        <div class="service-grid">
            <article class="service-card">
                <h3>资深团队</h3>
                <p>核心成员均来自一线互联网与咨询公司，平均从业年限超过十年。</p>
            </article>
            <article class="service-card">
                <h3>行业沉淀</h3>
                <p>在制造、零售、金融、医疗行业积累了可复用的架构资产与实施经验。</p>
            </article>
            <article class="service-card">
                <h3>交付透明</h3>
                <p>以里程碑和可量化指标管理项目，客户随时掌握真实进展。</p>
            </article>
            <article class="service-card">
                <h3>长期陪伴</h3>
                <p>项目上线只是开始，我们提供持续优化与安全运营服务。</p>
            </article>
        </div>
    </div>
</section>

<section class="cta-band" style="padding-top: 88px;">
    <div class="container">
        <div class="cta-inner">
            <div>
                <h2>与我们一起，构建更好的数字化未来</h2>
                <p>欢迎联系我们，了解适合您业务的解决方案。</p>
            </div>
            <a class="btn btn-primary" href="contact.php">联系我们</a>
        </div>
    </div>
</section>

<?php include __DIR__ . '/includes/footer.php'; ?>
