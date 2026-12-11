<script setup lang="ts">
import { href } from '../lib/router';
import { guideOpen } from '../lib/guide';

const steps = [
  {
    icon: 'pi pi-box',
    title: 'A benchmark is defined',
    text: 'One simulation problem with its parameters and metrics, in a versioned repository.',
  },
  {
    icon: 'pi pi-cog',
    title: 'Codes compute it',
    text: 'Each software runs the benchmark and publishes its result as a research object on RoHub.',
  },
  {
    icon: 'pi pi-sync',
    title: 'The platform reads it',
    text: 'Benchmarks and results come live from the RoHub SPARQL endpoint.',
  },
  {
    icon: 'pi pi-chart-line',
    title: 'You compare',
    text: 'Plot and table side by side, and download data and figures with their provenance.',
  },
];
</script>

<template>
  <article class="about">
    <nav class="crumbs" aria-label="Breadcrumb">
      <a :href="href({ name: 'home' })">Home</a>
      <span aria-hidden="true">/</span>
      <span aria-current="page">About</span>
    </nav>

    <header class="about-hero">
      <h1>About the model validation platform</h1>
      <p>
        Published results of different simulation codes for the same benchmark problem, side by
        side, with the data and provenance behind each one. Results are compared, not ranked.
      </p>
    </header>

    <section aria-labelledby="about-how">
      <h2 id="about-how">How it works</h2>
      <ol class="about-flow">
        <li v-for="(step, index) in steps" :key="step.title">
          <span class="about-ic"><i :class="step.icon" aria-hidden="true"></i></span>
          <span class="about-step">Step {{ index + 1 }}</span>
          <b>{{ step.title }}</b>
          <p>{{ step.text }}</p>
        </li>
      </ol>
    </section>

    <section aria-labelledby="about-more">
      <h2 id="about-more">In more detail</h2>
      <div class="about-cards">
        <div class="about-card">
          <span class="about-ic"><i class="pi pi-box" aria-hidden="true"></i></span>
          <div>
            <b>Benchmarks</b>
            <p>
              Each benchmark lives in a repository of the
              <a
                href="https://github.com/Simulation-Benchmarks"
                target="_blank"
                rel="noopener noreferrer"
                >Simulation-Benchmarks</a
              >
              organisation on GitHub, which describes the problem and how to compute and publish
              results for it.
            </p>
          </div>
        </div>
        <div class="about-card">
          <span class="about-ic"><i class="pi pi-database" aria-hidden="true"></i></span>
          <div>
            <b>Results with provenance</b>
            <p>
              A result is one complete computation by a software version, published on
              <a href="https://rohub.org/" target="_blank" rel="noopener noreferrer">RoHub</a> with
              its values in a named graph. Every result links to its research object, its source and
              its named graph.
            </p>
          </div>
        </div>
        <div class="about-card">
          <span class="about-ic"><i class="pi pi-server" aria-hidden="true"></i></span>
          <div>
            <b>Live data</b>
            <p>
              Data is read from the production RoHub SPARQL endpoint and kept for five minutes;
              Reload asks for fresh data. Logs lists the queries, and each comparison shows the
              query behind every result.
            </p>
          </div>
        </div>
        <div class="about-card">
          <span class="about-ic"><i class="pi pi-download" aria-hidden="true"></i></span>
          <div>
            <b>Provenance travels along</b>
            <p>
              Downloaded figures carry their provenance legend and metadata, and JSON downloads list
              the record of each result.
            </p>
          </div>
        </div>
        <div class="about-card">
          <span class="about-ic"><i class="pi pi-users" aria-hidden="true"></i></span>
          <div>
            <b>For whom</b>
            <p>
              Researchers choosing simulation software, developers checking their code against
              others, and benchmark maintainers.
            </p>
          </div>
        </div>
        <div class="about-card">
          <span class="about-ic"><i class="fa-brands fa-github" aria-hidden="true"></i></span>
          <div>
            <b>Open source</b>
            <p>
              Developed in the open as
              <a
                href="https://github.com/Simulation-Benchmarks/benchmark-dashboard"
                target="_blank"
                rel="noopener noreferrer"
                >benchmark-dashboard</a
              >, as part of
              <a href="https://nfdi4ing.de/" target="_blank" rel="noopener noreferrer">NFDI4Ing</a>,
              the German national research data infrastructure for engineering sciences.
            </p>
          </div>
        </div>
      </div>
    </section>

    <p class="about-next">
      <a class="btn" :href="href({ name: 'benchmarks', query: '' })"
        ><i class="pi pi-search" aria-hidden="true"></i>Browse the benchmarks</a
      >
      <button type="button" class="chip-btn" @click="guideOpen = true">
        <i class="pi pi-question-circle" aria-hidden="true"></i>Read the user guide
      </button>
    </p>
  </article>
</template>
