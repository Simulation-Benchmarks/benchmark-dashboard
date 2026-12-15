<script setup lang="ts">
// The benchmark's coloured tags (verification/validation, field, governing
// equations, regime, dimension, study type) from its platform metadata.
// Shows nothing while loading or when the benchmark has no such data.
import { ref, watch } from 'vue';
import { api } from '../lib/api';
import { benchmarkTags, type Tag } from '../lib/platform';

const props = defineProps<{ benchmarkUrl: string; small?: boolean }>();
const tags = ref<Tag[]>([]);

watch(
  () => props.benchmarkUrl,
  async (url) => {
    tags.value = [];
    if (!url) return;
    try {
      const result = await api.benchmarkPlatform(url);
      if (url === props.benchmarkUrl) tags.value = benchmarkTags(result.benchmark?.benchmark);
    } catch {
      // No tags without metadata.
    }
  },
  { immediate: true },
);
</script>

<template>
  <ul v-if="tags.length" class="bench-tags" :class="{ small }" aria-label="Tags">
    <li
      v-for="tag in tags"
      :key="`${tag.kind}:${tag.label}`"
      :class="tag.kind.startsWith('vv') ? ['vv', tag.kind] : ['tag', `tag-${tag.kind}`]"
    >
      {{ tag.label }}
    </li>
  </ul>
</template>
