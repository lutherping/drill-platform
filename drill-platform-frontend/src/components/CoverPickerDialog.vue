<template>
  <el-dialog
    :model-value="modelValue"
    :title="`更换封面插图 — ${targetTitle}`"
    width="840px"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="picker-wrap">
      <div class="preview-row">
        <div class="preview-frame">
          <img :src="selectedUrl" alt="cover preview" class="preview-img" />
          <span class="preview-tag">16:9 实时预览</span>
        </div>

        <div class="upload-box">
          <div class="up-title">上传本地自定义插图</div>
          <p class="up-desc">支持上传 PNG / JPG / WEBP / SVG 横版图片，上传后点击右下角【确认应用】立即生效。</p>
          <label class="upload-btn-big">
            <input type="file" accept="image/*" hidden :disabled="uploading" @change="handleFileUpload" />
            <el-icon><UploadFilled /></el-icon>
            <span>{{ uploading ? '正在上传图片...' : '选择本地图片上传' }}</span>
          </label>
        </div>
      </div>

      <div class="gallery-title">或直接选用内置 {{ PRESET_COVERS.length }} 套高清赛博靶场主题插图：</div>
      <div class="preset-grid">
        <div
          v-for="item in PRESET_COVERS"
          :key="item.url"
          class="preset-item"
          :class="{ active: selectedUrl === item.url }"
          @click="selectedUrl = item.url"
        >
          <img :src="item.url" :alt="item.label" />
          <div class="preset-name">{{ item.label }}</div>
        </div>
      </div>
    </div>

    <template #footer>
      <div style="display: flex; justify-content: flex-end; gap: 10px">
        <button type="button" class="btn-cyber ghost" @click="emit('update:modelValue', false)">取消</button>
        <button type="button" class="btn-cyber primary" :disabled="saving" @click="saveCover">
          {{ saving ? '正在保存...' : '确认应用插图' }}
        </button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { PRESET_COVERS, resolveScenarioCover } from '@/utils/rangeHelpers'

const props = defineProps<{
  modelValue: boolean
  scenario?: any | null
  categoryItem?: any | null
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'updated', data: any): void
}>()

const selectedUrl = ref('/covers/web_vuln.jpg')
const uploading = ref(false)
const saving = ref(false)

const targetTitle = computed(() => props.categoryItem?.name || props.scenario?.title || '')

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return
    if (props.categoryItem) {
      selectedUrl.value = props.categoryItem.cover_url || '/covers/web_vuln.jpg'
    } else if (props.scenario) {
      selectedUrl.value = resolveScenarioCover(props.scenario)
    }
  }
)

async function handleFileUpload(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const { data } = await http.post('/range/covers/upload', fd)
    selectedUrl.value = data.cover_url
    ElMessage.success('自定义图片已上传，点击【确认应用插图】即可保存')
  } finally {
    uploading.value = false
    input.value = ''
  }
}

async function saveCover() {
  saving.value = true
  try {
    if (props.categoryItem?.key) {
      const { data } = await http.put(`/range/categories/${props.categoryItem.key}`, {
        name: props.categoryItem.name,
        en_tag: props.categoryItem.en_tag || '',
        subtitle: props.categoryItem.subtitle || '',
        cover_url: selectedUrl.value,
        default_vmid: props.categoryItem.default_vmid ?? null
      })
      ElMessage.success('场景类别封面已更换')
      emit('updated', { ...props.categoryItem, cover_url: data.cover_url })
    } else if (props.scenario?.id) {
      const { data } = await http.put(`/range/scenarios/${props.scenario.id}/cover`, {
        cover_url: selectedUrl.value
      })
      ElMessage.success('场景封面插图已更新')
      emit('updated', data)
    }
    emit('update:modelValue', false)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.picker-wrap {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.preview-row {
  display: grid;
  grid-template-columns: 260px 1fr;
  gap: 18px;
  align-items: center;
  background: rgba(8, 12, 22, 0.72);
  border: 1px solid rgba(56, 189, 248, 0.24);
  border-radius: 12px;
  padding: 14px;
}
.preview-frame {
  position: relative;
  width: 260px;
  height: 146px;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid rgba(34, 211, 238, 0.38);
}
.preview-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.preview-tag {
  position: absolute;
  bottom: 8px;
  left: 8px;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 5px;
  background: rgba(9, 13, 22, 0.84);
  color: #22d3ee;
}
.upload-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.up-title {
  font-size: 15px;
  font-weight: 700;
  color: #f8fafc;
}
.up-desc {
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.55;
}
.upload-btn-big {
  margin-top: 4px;
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 18px;
  border-radius: 9px;
  background: rgba(6, 182, 212, 0.16);
  border: 1px dashed rgba(34, 211, 238, 0.55);
  color: #22d3ee;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}
.upload-btn-big:hover {
  background: #06b6d4;
  color: #06131c;
}
.gallery-title {
  font-size: 13px;
  font-weight: 700;
  color: #cbd5e1;
}
.preset-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  max-height: 340px;
  overflow-y: auto;
  padding-right: 4px;
}
.preset-item {
  border-radius: 9px;
  overflow: hidden;
  border: 2px solid rgba(148, 163, 184, 0.16);
  cursor: pointer;
  transition: all 0.18s;
  background: #0d1320;
}
.preset-item img {
  width: 100%;
  height: 82px;
  object-fit: cover;
  display: block;
}
.preset-item:hover {
  border-color: rgba(34, 211, 238, 0.55);
  transform: translateY(-2px);
}
.preset-item.active {
  border-color: #22d3ee;
  box-shadow: 0 0 14px rgba(34, 211, 238, 0.35);
}
.preset-name {
  padding: 5px 8px;
  font-size: 11px;
  font-weight: 600;
  color: #e2e8f0;
  text-align: center;
  background: rgba(15, 23, 42, 0.92);
}
</style>
