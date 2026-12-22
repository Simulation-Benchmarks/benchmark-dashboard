<script setup lang="ts">
// The benchmark's coloured tags (verification/validation, field, governing
// equations, regime, dimension, study type) from its platform metadata on
// RoHub, and optionally its research field as text, as in the mockup.
// Until the metadata has tags, placeholders tag1, tag2, tag3 mark where they
// go.
import { ref, watch } from 'vue';
import { api } from '../lib/api';
import { benchmarkTags, isEmpty, tagGroup, text, type Tag } from '../lib/platform';
import { openTagGuide } from '../lib/guide';

const props = defineProps<{ benchmarkUrl: string; small?: boolean; withField?: boolean }>();
const tags = ref<Tag[]>([]);
const field = ref('');
const loaded = ref(false);
// Placeholders in the colours of three kinds of tag, so the design shows.
const PLACEHOLDERS = [
  { label: 'tag1', full: 'tag1', kind: 'model' },
  { label: 'tag2', full: 'tag2', kind: 'regime' },
  { label: 'tag3', full: 'tag3', kind: 'study' },
];
function open(event: Event, target: string): void {
  event.stopPropagation();
  openTagGuide(target);
}

watch(
  () => props.benchmarkUrl,
  async (url) => {
    tags.value = [];
    field.value = '';
    loaded.value = false;
    if (!url) return;
    try {
      const result = await api.benchmarkPlatform(url);
      if (url !== props.benchmarkUrl) return;
      tags.value = benchmarkTags(result.benchmark?.benchmark);
      const value = result.benchmark?.benchmark?.research_field;
      field.value = isEmpty(value) ? '' : text(value);
    } catch {
      // No tags without metadata.
    }
    if (url === props.benchmarkUrl) loaded.value = true;
  },
  { immediate: true },
);
</script>

<template>
  <p v-if="withField && field" class="bench-field">{{ field }}</p>
  <ul v-if="tags.length" class="bench-tags" :class="{ small }" aria-label="Tags">
    <li v-for="tag in tags" :key="`${tag.kind}:${tag.label}`">
      <button
        type="button"
        :class="tag.kind.startsWith('vv') ? ['vv', tag.kind] : ['tag', `tag-${tag.kind}`]"
        :title="`${tag.full}: what it means, in the user guide`"
        @click="open($event, `${tagGroup(tag.kind)}:${tag.label}`)"
      >
        {{ tag.label }}
      </button>
    </li>
  </ul>
  <ul
    v-else-if="loaded"
    class="bench-tags placeholder"
    :class="{ small }"
    aria-label="Tags (none in the metadata yet)"
  >
    <li v-for="item in PLACEHOLDERS" :key="item.label">
      <button
        type="button"
        :class="['tag', `tag-${item.kind}`]"
        title="Tags: what they are, in the user guide"
        @click="open($event, 'tags')"
      >
        {{ item.label }}
      </button>
    </li>
  </ul>
</template>
