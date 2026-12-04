<template>
  <div class="vnnox-view">
    <VnnoxScreensControl />
  </div>
</template>

<script setup lang="ts">
import VnnoxScreensControl from '@/components/operator/VnnoxScreensControl.vue'
</script>

<style scoped>
.vnnox-view {
  height: calc(100vh - 4rem);
  display: flex;
  flex-direction: column;
  background-color: #f1f5f9;
  overflow: hidden;
}
</style>
