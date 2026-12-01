<template>
  <div class="categories-hall">
    <!-- 顶部总览横幅 + 五网口标准架构指示条 -->
    <section class="hall-hero range-panel">
      <div class="hero-top">
        <div class="hero-text">
          <div class="title-line">
            <h1 class="main-title">实战演练六大场景库</h1>
            <span class="arch-pill">一机多快照秒级切换 · 四大配套资料直下 · 客户网即插即演</span>
          </div>
          <p class="main-desc">
            每个场景类别对应独立承载靶机，同一靶机内通过不同快照承载多个具体演练场景（如勒索、挖矿、木马、蠕虫）；点击进入任意类别即可选择具体场景快照启动，并获取远程展示与应急处置连接地址。
          </p>
        </div>

        <div class="hero-btns">
          <button class="btn-cyber ghost" @click="router.push('/waf')">
            <el-icon><Umbrella /></el-icon>
            <span>内置 WAF 防护</span>
          </button>
          <button class="btn-cyber primary" @click="openCreateGlobal">
            <el-icon><Plus /></el-icon>
            <span>添加场景快照</span>
          </button>
        </div>
      </div>

      <!-- 一体机标准网口角色可视化说明条 -->
      <div class="ports-bar">
        <div class="port-chip">
          <span class="p-dot cyan"></span>
          <span class="p-id">第1口 vmbr0</span>
          <span class="p-desc">平台管理口 (3.3.3.x)</span>
        </div>
        <div class="port-chip">
          <span class="p-dot blue"></span>
          <span class="p-id">第2口 vmbr1</span>
          <span class="p-desc">客户网演练口 (DHCP/静态IP)</span>
        </div>
        <div class="port-chip">
          <span class="p-dot amber"></span>
          <span class="p-id">第3口 vmbr2</span>
          <span class="p-desc">攻击人员直连专口 (10.10.30.x)</span>
        </div>
        <div class="port-chip">
          <span class="p-dot emerald"></span>
          <span class="p-id">第4口 vmbr3</span>
          <span class="p-desc">应急处置直连专口 (10.10.40.x 断网不断连)</span>
        </div>
        <div class="port-chip">
          <span class="p-dot violet"></span>
          <span class="p-id">仅主机口 vmbr10</span>
          <span class="p-desc">综合场景内网横向隔离通信</span>
        </div>
      </div>
    </section>

    <!-- 六大场景类别高质感视觉大卡片 (3 x 2) -->
    <section v-loading="loading" class="cat-grid">
      <article
        v-for="cat in categories"
        :key="cat.key"
        class="range-card cat-card"
        :style="{ '--card-accent': getCategoryMeta(cat.key).gradient }"
        @click="enterCategory(cat.key)"
      >
        <!-- 16:9 顶部场景类别专属高清插图 -->
        <div class="cat-cover">
          <img :src="cat.cover_url || getCategoryMeta(cat.key).defaultCover" :alt="cat.name" decoding="async" class="cover-img" />
          <div class="cover-mask"></div>

          <div class="cover-top">
            <span
              class="en-badge"
              :style="{
                color: getCategoryMeta(cat.key).color,
                background: getCategoryMeta(cat.key).bg,
                borderColor: getCategoryMeta(cat.key).border
              }"
            >
              {{ cat.en_tag || getCategoryMeta(cat.key).enTag }}
            </span>

            <div class="count-badge" :class="{ running: cat.running_count > 0 }">
              <span class="status-dot" :class="cat.running_count > 0 ? 'running' : 'stopped'"></span>
              <span v-if="cat.running_count > 0">{{ cat.running_count }} 个运行中</span>
              <span v-else>{{ cat.scenario_count }} 个场景快照</span>
            </div>
          </div>

          <div class="cover-bottom">
            <span class="vm-chip">
              <template v-if="cat.key === 'combo_lateral'">多靶机配合 · 双网卡+仅主机内网</template>
              <template v-else>承载靶机: VM #{{ cat.default_vmid || '-' }}</template>
            </span>

            <button
              type="button"
              class="change-img-btn"
              title="更换该场景类别封面插图"
              @click.stop="openCatCoverPicker(cat)"
            >
              <el-icon><Picture /></el-icon>
              <span>更换插图</span>
            </button>
          </div>
        </div>

        <!-- 类别卡片内容区 -->
        <div class="cat-body">
          <h2 class="cat-name">{{ cat.name }}</h2>
          <p class="cat-sub">{{ cat.subtitle }}</p>

          <!-- 子场景快照预览胶囊 -->
          <div class="sub-preview">
            <div class="sub-label">包含具体演练场景快照：</div>
            <div class="sub-tags">
              <span
                v-for="(t, idx) in cat.sample_titles"
                :key="idx"
                class="sub-pill"
              >
                {{ t }}
              </span>
              <span v-if="!cat.sample_titles?.length" class="sub-empty">点击进入添加首个场景快照</span>
            </div>
          </div>

          <div class="cat-footer">
            <span class="delivery-tip">{{ getCategoryMeta(cat.key).deliveryHint }}</span>
            <button type="button" class="enter-btn" @click.stop="enterCategory(cat.key)">
              <span>选择场景快照</span>
              <el-icon><ArrowRight /></el-icon>
            </button>
          </div>
        </div>
      </article>
    </section>

    <!-- 全局新建子场景快照弹窗 -->
    <ScenarioEditorDialog v-model="editorVisible" @saved="fetchCategories" />

    <!-- 更换场景类别封面插图弹窗 -->
    <CoverPickerDialog
      v-model="coverVisible"
      :category-item="editingCat"
      @updated="onCatCoverUpdated"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import http from '@/api/http'
import CoverPickerDialog from '@/components/CoverPickerDialog.vue'
import ScenarioEditorDialog from '@/components/ScenarioEditorDialog.vue'
import { getCategoryMeta } from '@/utils/rangeHelpers'

const router = useRouter()
const loading = ref(false)
const categories = ref<any[]>([])

const editorVisible = ref(false)
const coverVisible = ref(false)
const editingCat = ref<any | null>(null)

async function fetchCategories() {
  loading.value = true
  try {
    const { data } = await http.get('/range/categories')
    categories.value = data || []
  } finally {
    loading.value = false
  }
}

function enterCategory(key: string) {
  router.push(`/scenarios/category/${key}`)
}

function openCreateGlobal() {
  editorVisible.value = true
}

function openCatCoverPicker(cat: any) {
  editingCat.value = cat
  coverVisible.value = true
}

function onCatCoverUpdated(updated: any) {
  const idx = categories.value.findIndex((c) => c.key === updated.key)
  if (idx !== -1) categories.value[idx].cover_url = updated.cover_url
}

onMounted(fetchCategories)
</script>

<style scoped>
.categories-hall {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.hall-hero {
  display: flex;
  flex-direction: column;
  gap: 16px;
  background:
    radial-gradient(ellipse 55% 95% at 90% 5%, rgba(6, 182, 212, 0.16), transparent 70%),
    linear-gradient(135deg, rgba(18, 29, 52, 0.96) 0%, rgba(11, 17, 31, 0.98) 100%);
  border-color: rgba(34, 211, 238, 0.28);
}
.hero-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
}
.title-line {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 6px;
  flex-wrap: wrap;
}
.main-title {
  font-size: 24px;
  font-weight: 800;
  color: #f8fafc;
  letter-spacing: 0.4px;
}
.arch-pill {
  font-size: 12px;
  color: #22d3ee;
  background: rgba(6, 182, 212, 0.14);
  border: 1px solid rgba(34, 211, 238, 0.35);
  padding: 3px 12px;
  border-radius: 100px;
}
.main-desc {
  font-size: 13px;
  color: #94a3b8;
  max-width: 920px;
  line-height: 1.6;
}
.hero-btns {
  display: flex;
  gap: 10px;
  flex-shrink: 0;
}

.ports-bar {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 10px;
  padding-top: 14px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
}
.port-chip {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 12px;
  border-radius: 9px;
  background: rgba(7, 11, 20, 0.6);
  border: 1px solid rgba(148, 163, 184, 0.13);
  font-size: 12px;
}
.p-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}
.p-dot.cyan { background: #22d3ee; box-shadow: 0 0 8px #22d3ee; }
.p-dot.blue { background: #3b82f6; box-shadow: 0 0 8px #3b82f6; }
.p-dot.emerald { background: #10b981; box-shadow: 0 0 8px #10b981; }
.p-dot.amber { background: #f59e0b; box-shadow: 0 0 8px #f59e0b; }
.p-dot.violet { background: #a855f7; box-shadow: 0 0 8px #a855f7; }
.p-id {
  font-weight: 700;
  color: #f1f5f9;
  font-family: Consolas, monospace;
  white-space: nowrap;
}
.p-desc {
  color: #8b9bb4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cat-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 22px;
}

.cat-card {
  padding: 0;
  display: flex;
  flex-direction: column;
  cursor: pointer;
}

.cat-cover {
  position: relative;
  width: 100%;
  height: 202px;
  overflow: hidden;
  background: #070b14;
}
.cover-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.48s cubic-bezier(0.22, 1, 0.36, 1), filter 0.35s ease;
}
.cat-card:hover .cover-img {
  transform: scale(1.07);
  filter: brightness(1.08);
}
.cover-mask {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    180deg,
    rgba(7, 11, 20, 0.35) 0%,
    rgba(7, 11, 20, 0.06) 40%,
    rgba(14, 21, 38, 0.88) 85%,
    rgba(18, 27, 48, 1) 100%
  );
}

.cover-top {
  position: absolute;
  top: 13px;
  left: 14px;
  right: 14px;
  z-index: 2;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.en-badge {
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.6px;
  padding: 3px 10px;
  border-radius: 6px;
  border: 1px solid;
}
.count-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  padding: 3px 11px;
  border-radius: 100px;
  background: rgba(8, 13, 24, 0.88);
  border: 1px solid rgba(148, 163, 184, 0.25);
  color: #cbd5e1;
}
.count-badge.running {
  color: #34d399;
  background: rgba(6, 38, 29, 0.92);
  border-color: rgba(16, 185, 129, 0.48);
}

.cover-bottom {
  position: absolute;
  left: 14px;
  right: 14px;
  bottom: 10px;
  z-index: 2;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.vm-chip {
  font-size: 11px;
  font-family: Consolas, monospace;
  color: #e2e8f0;
  background: rgba(8, 13, 25, 0.88);
  border: 1px solid rgba(148, 163, 184, 0.24);
  padding: 3px 10px;
  border-radius: 6px;
}
.change-img-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(9, 15, 28, 0.84);
  border: 1px solid rgba(34, 211, 238, 0.42);
  color: #22d3ee;
  cursor: pointer;
  opacity: 0.75;
  transition: all 0.2s;
}
.cat-card:hover .change-img-btn {
  opacity: 1;
}
.change-img-btn:hover {
  background: #06b6d4;
  color: #041017;
}

.cat-body {
  padding: 16px 20px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  flex: 1;
}
.cat-name {
  font-size: 19px;
  font-weight: 800;
  color: #f8fafc;
}
.cat-card:hover .cat-name {
  color: #22d3ee;
}
.cat-sub {
  font-size: 13px;
  color: #94a3b8;
  line-height: 1.55;
  min-height: 40px;
}

.sub-preview {
  background: rgba(7, 11, 20, 0.62);
  border: 1px solid rgba(148, 163, 184, 0.13);
  border-radius: 10px;
  padding: 10px 12px;
  margin-top: auto;
}
.sub-label {
  font-size: 11px;
  color: #64748b;
  margin-bottom: 7px;
}
.sub-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.sub-pill {
  font-size: 12px;
  color: #cbd5e1;
  background: rgba(30, 41, 59, 0.82);
  border: 1px solid rgba(148, 163, 184, 0.16);
  padding: 3px 9px;
  border-radius: 6px;
}
.sub-empty {
  font-size: 12px;
  color: #64748b;
}

.cat-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding-top: 12px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
}
.delivery-tip {
  font-size: 11px;
  color: #7e8da4;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.enter-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  padding: 0 14px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 700;
  background: linear-gradient(135deg, #06b6d4 0%, #2563eb 100%);
  color: #fff;
  border: none;
  cursor: pointer;
  flex-shrink: 0;
}

@media (max-width: 1260px) {
  .cat-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .ports-bar {
    grid-template-columns: repeat(3, 1fr);
  }
}
@media (max-width: 820px) {
  .cat-grid {
    grid-template-columns: 1fr;
  }
}
</style>
