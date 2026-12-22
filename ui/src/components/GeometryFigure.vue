<script setup lang="ts">
// The benchmark's geometry picture -- from its results' RO-Crates, served by
// the dashboard's backend -- with the credit its license asks for: who made
// it, the license and where it is from (the benchmark repository, the cited
// paper, a drawing benchmantic made from the metadata, or Wikimedia
// Commons). A placeholder while there is none.
import { computed, ref, watch } from 'vue';
import { api } from '../lib/api';
import { geometryImage, type PlatformValue } from '../lib/platform';

const props = defineProps<{
  part: Record<string, PlatformValue>;
  benchmarkUrl?: string;
  caption?: string;
  boxClass?: string;
}>();
const info = computed(() => geometryImage(props.part));
const src = ref<string | null>(null);
watch(
  () => [props.benchmarkUrl, info.value !== null] as const,
  async ([url, has]) => {
    src.value = null;
    if (url && has) src.value = await api.geometry(url);
  },
  { immediate: true },
);
const where = computed(
  () =>
    ({
      repository: 'from the benchmark repository',
      paper: 'from the cited paper',
      drawing: 'drawn from the benchmark metadata',
      wikimedia: 'via Wikimedia Commons',
      '': '',
    })[info.value?.source || ''],
);
</script>

<template>
  <div class="geo-fig">
    <a
      v-if="src && info"
      class="geo-img"
      :class="boxClass"
      :href="info.page || undefined"
      target="_blank"
      rel="noopener noreferrer"
      :title="info.page ? 'Open the source of the picture' : undefined"
    >
      <img :src="src" :alt="caption ? `Geometry: ${caption}` : 'Geometry of the benchmark'" />
    </a>
    <div v-else :class="boxClass" role="img" aria-label="Geometry (no picture in the metadata yet)">
      <i class="pi pi-image" aria-hidden="true"></i><span>Geometry</span>
    </div>
    <p v-if="src && info" class="geo-credit">
      Picture:
      <template v-if="info.credit"
        ><a v-if="info.page" :href="info.page" target="_blank" rel="noopener noreferrer">{{
          info.credit
        }}</a
        ><template v-else>{{ info.credit }}</template></template
      ><template v-else>{{ where }}</template
      ><template v-if="info.author && info.source !== 'paper'">, {{ info.author }}</template
      ><template v-if="info.license"
        >,
        <a
          v-if="info.licenseUrl"
          :href="info.licenseUrl"
          target="_blank"
          rel="noopener noreferrer"
          >{{ info.license }}</a
        ><template v-else>{{ info.license }}</template></template
      ><template v-if="info.article">
        ·
        <a :href="info.article" target="_blank" rel="noopener noreferrer"
          >Wikipedia article</a
        ></template
      >
    </p>
  </div>
</template>
