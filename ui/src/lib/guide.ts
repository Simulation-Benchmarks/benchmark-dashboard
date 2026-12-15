import { ref } from 'vue';

/** Open state of the user guide, shared by the header and the footer. */
export const guideOpen = ref(false);

/** The tag (kind:label) or tag kind the guide should show; null for none. */
export const guideTag = ref<string | null>(null);

/** Open the user guide at its table of tags, at one tag or one kind of tag. */
export function openTagGuide(target: string): void {
  guideTag.value = target;
  guideOpen.value = true;
}

export function tagSlug(value: string): string {
  return (
    'tg-' +
    value
      .toLowerCase()
      .normalize('NFKD')
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
  );
}
