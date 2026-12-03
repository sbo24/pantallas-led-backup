<template>
  <div class="vnnox-schedule-view">
    <VnnoxSchedulePlanner />
  </div>
</template>

<script setup lang="ts">
import VnnoxSchedulePlanner from '@/components/operator/VnnoxSchedulePlanner.vue'
</script>

<style scoped>
.vnnox-schedule-view {
  height: calc(100vh - 4rem);
  display: flex;
  flex-direction: column;
  background-color: #f1f5f9;
  overflow: hidden;
}
</style>
