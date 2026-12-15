import { ref } from 'vue';

export type Route =
  | { name: 'home' }
  | { name: 'about' }
  | { name: 'benchmarks'; query: string }
  | { name: 'benchmark'; benchmarkUrl: string }
  | { name: 'compare'; runIds: string[]; tab?: CompareTab };

export type CompareTab = 'plot' | 'values' | 'details';

const TABS: CompareTab[] = ['plot', 'values', 'details'];

function parse(hash: string): Route {
  const [path, search = ''] = hash.replace(/^#\/?/, '').split('?');
  const params = new URLSearchParams(search);
  if (path === 'about') return { name: 'about' };
  if (path === 'benchmarks') return { name: 'benchmarks', query: params.get('q') || '' };
  if (path === 'benchmark' && params.get('url'))
    return { name: 'benchmark', benchmarkUrl: params.get('url') || '' };
  if (path === 'compare') {
    const runIds = params.getAll('run').filter(Boolean);
    if (runIds.length)
      return {
        name: 'compare',
        runIds,
        tab: TABS.find((tab) => tab === params.get('tab')) || 'plot',
      };
  }
  return { name: 'home' };
}

export function href(route: Route): string {
  const params = new URLSearchParams();
  if (route.name === 'about') return '#/about';
  if (route.name === 'benchmarks') {
    if (route.query) params.set('q', route.query);
    return `#/benchmarks${params.size ? `?${params}` : ''}`;
  }
  if (route.name === 'benchmark') {
    params.set('url', route.benchmarkUrl);
    return `#/benchmark?${params}`;
  }
  if (route.name === 'compare') {
    route.runIds.forEach((id) => params.append('run', id));
    if (route.tab && route.tab !== 'plot') params.set('tab', route.tab);
    return `#/compare?${params}`;
  }
  return '#/';
}

export const route = ref<Route>(parse(window.location.hash));

export function navigate(next: Route, replace = false): void {
  const target = href(next);
  if (replace) window.history.replaceState(null, '', target);
  else if (window.location.hash !== target) window.history.pushState(null, '', target);
  route.value = parse(target);
  window.scrollTo({ top: 0 });
}

window.addEventListener('popstate', () => {
  route.value = parse(window.location.hash);
});
window.addEventListener('hashchange', () => {
  route.value = parse(window.location.hash);
});
