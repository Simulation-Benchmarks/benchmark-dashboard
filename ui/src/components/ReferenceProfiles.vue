<script setup lang="ts">
// The reference solution along one coordinate (benchmark.reference_profiles,
// evaluated by benchmantic from the metadata). Curves with different units are
// each scaled to their own maximum, which their label gives.
import { computed } from 'vue';
import { texInline } from '../lib/math';
import { prettyUnit, type Profiles } from '../lib/platform';

const props = defineProps<{ profiles: Profiles }>();

const W = 460;
const H = 330;
const pad = { left: 56, right: 20, top: 24, bottom: 62 };
const iw = W - pad.left - pad.right;
const ih = H - pad.top - pad.bottom;

function nice(value: number): string {
  if (value === 0) return '0';
  const a = Math.abs(value);
  return a >= 1000 || a < 0.01
    ? value.toPrecision(4).replace(/\.?0+$/, '')
    : String(+value.toPrecision(3));
}

const view = computed(() => {
  const xs = props.profiles.x.values;
  const x0 = xs[0];
  const x1 = xs[xs.length - 1];
  const scaled = props.profiles.curves.map((curve) => {
    const peak = Math.max(...curve.values.map(Math.abs)) || 1;
    const at = curve.values.reduce(
      (best, v, i) => (Math.abs(v) > Math.abs(curve.values[best]) ? i : best),
      0,
    );
    return { ...curve, peak: curve.values[at], norm: curve.values.map((v) => v / peak) };
  });
  const low = Math.min(0, ...scaled.flatMap((c) => c.norm));
  const X = (x: number) => pad.left + ((x - x0) / (x1 - x0 || 1)) * iw;
  const Y = (y: number) => pad.top + ((1 - y) / (1 - low || 1)) * ih;
  const lines = scaled.map((curve, k) => {
    const d = curve.norm
      .map((y, i) => `${i ? 'L' : 'M'}${X(xs[i]).toFixed(1)} ${Y(y).toFixed(1)}`)
      .join(' ');
    // the label beside the curve, at a third (first curve) or two thirds (the next) of the way
    const i = Math.round((xs.length - 1) * (k % 2 ? 0.42 : 0.08));
    return {
      d,
      dashed: curve.style === 'dashed',
      left: (X(xs[i]) / W) * 100,
      top: (Y(curve.norm[i]) / H) * 100,
      label: texInline(curve.label),
      max: `max ${curve.peak < 0 ? '−' : ''}${nice(Math.abs(curve.peak))}${curve.unit ? ' ' + prettyUnit(curve.unit) : ''}`,
      dashedLabel: curve.style === 'dashed',
    };
  });
  const ticks = [x0, (x0 + x1) / 2, x1].map((x) => ({ x: X(x), text: nice(x) }));
  return { lines, ticks, zeroY: Y(0), topY: Y(1), lowY: Y(low), low, X, Y };
});
const xTitle = computed(() => {
  const x = props.profiles.x;
  return `${x.label || x.symbol}${x.unit ? ` [${prettyUnit(x.unit)}]` : ''}`;
});
</script>

<template>
  <div class="ref-prof">
    <svg :viewBox="`0 0 ${W} ${H}`" role="img" :aria-label="`Reference solution along ${xTitle}`">
      <g class="grid">
        <line
          v-for="t in view.ticks"
          :key="t.x"
          :x1="t.x"
          :x2="t.x"
          :y1="view.topY"
          :y2="view.lowY"
        />
        <line :x1="pad.left" :x2="W - pad.right" :y1="view.topY" :y2="view.topY" />
        <line
          :x1="pad.left"
          :x2="W - pad.right"
          :y1="(view.topY + view.zeroY) / 2"
          :y2="(view.topY + view.zeroY) / 2"
        />
        <line class="axis" :x1="pad.left" :x2="W - pad.right" :y1="view.zeroY" :y2="view.zeroY" />
      </g>
      <text
        class="ax"
        :x="pad.left - 10"
        :y="view.topY"
        text-anchor="end"
        dominant-baseline="middle"
      >
        max
      </text>
      <text
        class="ax"
        :x="pad.left - 10"
        :y="view.zeroY"
        text-anchor="end"
        dominant-baseline="middle"
      >
        0
      </text>
      <text
        v-if="view.low < 0"
        class="ax"
        :x="pad.left - 10"
        :y="view.lowY"
        text-anchor="end"
        dominant-baseline="middle"
      >
        −max
      </text>
      <text
        v-for="t in view.ticks"
        :key="'t' + t.x"
        class="ax"
        :x="t.x"
        :y="view.lowY + 22"
        text-anchor="middle"
      >
        {{ t.text }}
      </text>
      <text class="ax" :x="pad.left + iw / 2" :y="H - 12" text-anchor="middle">{{ xTitle }}</text>
      <path
        v-for="(line, k) in view.lines"
        :key="'c' + k"
        :d="line.d"
        fill="none"
        :class="['curve', { dashed: line.dashed }]"
      />
    </svg>
    <div
      v-for="(line, k) in view.lines"
      :key="'l' + k"
      :class="['lab', { dashed: line.dashedLabel }]"
      :style="{ left: `${line.left}%`, top: `${line.top}%` }"
    >
      <span v-html="line.label"></span><br v-if="k > 0" /><span v-else>&nbsp;</span
      ><span class="mx">({{ line.max }})</span>
    </div>
  </div>
</template>

<style scoped>
.ref-prof {
  position: relative;
  background: var(--r-panel);
  border: 1px solid var(--r-rule);
  border-radius: 10px;
  padding: 8px;
}
svg {
  display: block;
  width: 100%;
  height: auto;
}
.grid line {
  stroke: var(--r-rule);
  stroke-width: 1;
}
.grid line.axis {
  stroke: #c9d0db;
}
.ax {
  font-size: 13px;
  fill: var(--r-muted);
}
.curve {
  stroke: #2f66ad;
  stroke-width: 3;
  stroke-linejoin: round;
}
.curve.dashed {
  stroke: #5a6270;
  stroke-dasharray: 9 6;
}
.lab {
  position: absolute;
  transform: translate(12px, -110%);
  font-size: 14px;
  color: #2f66ad;
  font-weight: 600;
  white-space: nowrap;
  pointer-events: none;
  text-shadow:
    0 0 3px var(--r-panel),
    0 0 3px var(--r-panel);
}
.lab.dashed {
  color: #5a6270;
  font-weight: 500;
  transform: translate(18px, 25%);
  line-height: 1.35;
}
.lab .mx {
  font-weight: 500;
}
</style>
