<?php
$page = 'news';
$title = '新闻中心 · 云帆科技';
include __DIR__ . '/includes/header.php';
?>

<section class="page-hero">
    <div class="container">
        <span class="eyebrow">新闻中心</span>
        <h1>公司动态与行业洞察</h1>
        <p>分享云帆科技在产品、服务与行业实践方面的最新进展，以及我们对数字化转型的观察与思考。</p>
    </div>
</section>

<section class="section">
    <div class="container">
        <div class="news-list">
            <article class="news-item">
                <time><b>18</b>2026-11</time>
                <div>
                    <h3>云帆科技通过 ISO 27001 信息安全管理体系认证</h3>
                    <p>经过六个月的体系建设与两轮外部审核，公司正式获得 ISO/IEC 27001 认证证书，标志着信息安全管理能力达到国际标准。</p>
                </div>
                <span class="arrow">›</span>
            </article>

            <article class="news-item">
                <time><b>05</b>2026-11</time>
                <div>
                    <h3>新一代数据中台产品正式发布</h3>
                    <p>新版本在实时计算、数据治理与可视化分析三大方向实现升级，并新增面向制造行业的设备数据分析模板。</p>
                </div>
                <span class="arrow">›</span>
            </article>

            <article class="news-item">
                <time><b>22</b>2026-10</time>
                <div>
                    <h3>受邀出席 2026 华东数字化转型峰会</h3>
                    <p>公司首席架构师在峰会发表主题演讲，分享制造业数据平台建设中的架构取舍与落地经验。</p>
                </div>
                <span class="arrow">›</span>
            </article>

            <article class="news-item">
                <time><b>09</b>2026-10</time>
                <div>
                    <h3>云帆科技与某大型零售集团达成战略合作</h3>
                    <p>双方将在会员数据平台与智能供应链方向展开深度合作，首期项目已完成启动会。</p>
                </div>
                <span class="arrow">›</span>
            </article>

            <article class="news-item">
                <time><b>26</b>2026-09</time>
                <div>
                    <h3>红蓝对抗实验室完成年度攻防演练</h3>
                    <p>安全团队完成本年度内部攻防演练，累计发现并修复 37 项安全风险，平均修复周期缩短至 4 天。</p>
                </div>
                <span class="arrow">›</span>
            </article>
        </div>
    </div>
</section>

<?php include __DIR__ . '/includes/footer.php'; ?>
