<script setup lang="ts">
/**
 * C1 列表页：筛选 + 卡片。
 *
 * 三个体验决定，都是踩过坑才这么写的：
 *
 * 1. 筛选条件写进 URL（`/cases?q=…&category=…`），刷新和"从详情页返回"
 *    都不会丢条件，也可以直接把人发一个带条件的链接。
 * 2. 分类/难度的候选项来自一次不带条件的查询，输入框仍可手填——
 *    后端没有 facets 接口，凭空硬编码一份分类表会和课程内容脱节。
 * 3. "没有案例"和"没有匹配"是两句话：前者说明还没发布，后者要给出清除筛选的出口。
 */

import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { ApiError, listCases, type CaseListItem } from "./api";

const route = useRoute();
const router = useRouter();

const keyword = ref("");
const category = ref("");
const level = ref("");

const items = ref<CaseListItem[]>([]);
const categories = ref<string[]>([]);
const levels = ref<string[]>([]);

const loading = ref(true);
const error = ref("");
/** 401 单独标出来，好给一个"重新登录"的出口，而不是让学生对着红条猜。 */
const expired = ref(false);

const filtered = computed(
  () => Boolean(keyword.value.trim() || category.value.trim() || level.value.trim()),
);

function messageOf(cause: unknown): string {
  return cause instanceof ApiError ? cause.message : "加载失败，请稍后重试。";
}

/** 首屏从 URL 取条件；参数可能是数组（?q=a&q=b），非字符串一律当没传。 */
function readQuery(): void {
  const { q, category: rawCategory, level: rawLevel } = route.query;
  keyword.value = typeof q === "string" ? q : "";
  category.value = typeof rawCategory === "string" ? rawCategory : "";
  level.value = typeof rawLevel === "string" ? rawLevel : "";
}

function writeQuery(): void {
  const query: Record<string, string> = {};
  const q = keyword.value.trim();
  const c = category.value.trim();
  const l = level.value.trim();
  if (q) query.q = q;
  if (c) query.category = c;
  if (l) query.level = l;
  void router.replace({ path: "/cases", query });
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  expired.value = false;
  try {
    const page = await listCases({
      q: keyword.value.trim() || undefined,
      category: category.value.trim() || undefined,
      level: level.value.trim() || undefined,
    });
    items.value = page.items;
  } catch (cause) {
    items.value = [];
    expired.value = cause instanceof ApiError && cause.status === 401;
    error.value = messageOf(cause);
  } finally {
    loading.value = false;
  }
}

/** 候选项拿不到也不影响筛选，所以这里把错误吞掉，只在输入框留手填的余地。 */
async function loadFacets(): Promise<void> {
  try {
    const { items: all } = await listCases();
    categories.value = [...new Set(all.map((item) => item.category))].sort((a, b) =>
      a.localeCompare(b, "zh-CN"),
    );
    levels.value = [...new Set(all.map((item) => item.level))];
  } catch {
    categories.value = [];
    levels.value = [];
  }
}

async function apply(): Promise<void> {
  writeQuery();
  await load();
}

async function reset(): Promise<void> {
  keyword.value = "";
  category.value = "";
  level.value = "";
  await apply();
}

onMounted(async () => {
  readQuery();
  await load();
  void loadFacets();
});
</script>

<template>
  <main class="page">
    <header>
      <div>
        <h1>课程案例</h1>
        <p class="meta">按分类与难度筛选；点开卡片查看讲义、代码单元与习题。</p>
      </div>
      <RouterLink class="ghost" to="/">返回首页</RouterLink>
    </header>

    <form class="filters" @submit.prevent="apply">
      <label>
        关键字
        <input v-model="keyword" placeholder="标题、描述或分类" autocomplete="off" />
      </label>
      <label>
        分类
        <input v-model="category" list="case-categories" placeholder="如 边缘检测" autocomplete="off" />
        <datalist id="case-categories">
          <option v-for="value in categories" :key="value" :value="value" />
        </datalist>
      </label>
      <label>
        难度
        <input v-model="level" list="case-levels" placeholder="如 入门" autocomplete="off" />
        <datalist id="case-levels">
          <option v-for="value in levels" :key="value" :value="value" />
        </datalist>
      </label>
      <div class="actions">
        <button type="submit" :disabled="loading">{{ loading ? "筛选中…" : "筛选" }}</button>
        <button type="button" class="ghost" :disabled="loading || !filtered" @click="reset">
          清除
        </button>
      </div>
    </form>

    <p v-if="error" class="banner error">
      加载失败：{{ error }}
      <RouterLink v-if="expired" class="banner-link" to="/login">重新登录</RouterLink>
    </p>

    <p v-else-if="loading" class="empty">加载中…</p>

    <template v-else>
      <p class="count">
        共 {{ items.length }} 条<template v-if="filtered">　已按条件筛选</template>
      </p>

      <p v-if="!items.length" class="empty">
        <template v-if="filtered">
          没有匹配的案例，换个条件或
          <button type="button" class="link" @click="reset">清除筛选</button>。
        </template>
        <template v-else>还没有已发布的案例。</template>
      </p>

      <ul v-else class="grid">
        <li v-for="item in items" :key="item.case_id" class="card">
          <RouterLink
            class="title"
            :to="`/cases/${encodeURIComponent(item.case_id)}/versions/${item.version}`"
          >
            {{ item.title }}
          </RouterLink>
          <p class="tags">
            <span class="tag">{{ item.category }}</span>
            <span class="tag level">{{ item.level }}</span>
            <span class="tag version">v{{ item.version }}</span>
          </p>
          <p class="cid">{{ item.case_id }}</p>
        </li>
      </ul>
    </template>
  </main>
</template>

<style scoped>
.page {
  max-width: 880px;
  margin: 0 auto;
  padding: 32px 24px 48px;
}
header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}
h1 {
  margin: 0;
  font-size: 22px;
  font-weight: 600;
}
.meta {
  margin: 4px 0 0;
  color: #667085;
  font-size: 13px;
}
.ghost {
  display: inline-block;
  padding: 7px 12px;
  background: #fff;
  border: 1px solid #d0d5dd;
  border-radius: 6px;
  color: #344054;
  font-size: 13px;
  text-decoration: none;
  cursor: pointer;
}
.ghost:disabled {
  color: #98a2b3;
  cursor: not-allowed;
}
.filters {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 12px;
  align-items: end;
  background: #fff;
  border: 1px solid #e2e6ec;
  border-radius: 10px;
  padding: 16px 18px;
  margin-bottom: 16px;
}
label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: #475467;
}
input {
  padding: 7px 9px;
  border: 1px solid #d0d5dd;
  border-radius: 6px;
  font-size: 13px;
  background: #fff;
  color: #1f2933;
}
input:focus {
  outline: 2px solid #bfd3fe;
  border-color: #1d4ed8;
}
.actions {
  display: flex;
  gap: 8px;
}
.actions button[type="submit"] {
  padding: 8px 16px;
  border: none;
  border-radius: 6px;
  background: #1d4ed8;
  color: #fff;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
}
.actions button[type="submit"]:disabled {
  background: #98a2b3;
  cursor: not-allowed;
}
.banner {
  margin: 0 0 14px;
  padding: 9px 12px;
  border-radius: 6px;
  font-size: 13px;
}
.banner.error {
  background: #fef3f2;
  color: #b42318;
}
.banner-link {
  margin-left: 8px;
  color: #b42318;
  font-weight: 600;
}
.count {
  margin: 0 0 10px;
  color: #667085;
  font-size: 12px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: #fff;
  border: 1px solid #e2e6ec;
  border-radius: 10px;
  padding: 16px 18px;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.card:hover {
  border-color: #b6c6e6;
  box-shadow: 0 2px 10px rgba(16, 24, 40, 0.06);
}
.title {
  color: #1d4ed8;
  font-size: 15px;
  font-weight: 600;
  text-decoration: none;
  line-height: 1.4;
}
.title:hover {
  text-decoration: underline;
}
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
}
.tag {
  padding: 1px 8px;
  border-radius: 999px;
  background: #eff4ff;
  color: #1d4ed8;
  font-size: 12px;
}
.tag.level {
  background: #f4f3ff;
  color: #5925dc;
}
.tag.version {
  background: #f2f4f7;
  color: #475467;
  font-family: Consolas, "Courier New", monospace;
}
.cid {
  margin: 0;
  color: #98a2b3;
  font-family: Consolas, "Courier New", monospace;
  font-size: 12px;
}
.empty {
  margin: 0;
  color: #98a2b3;
  font-size: 13px;
}
.link {
  padding: 0;
  border: none;
  background: none;
  color: #1d4ed8;
  font-size: 13px;
  text-decoration: underline;
  cursor: pointer;
}
</style>
