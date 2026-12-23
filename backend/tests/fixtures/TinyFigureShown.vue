<!-- Guardian fixture (backend/tests/guardians/test_a_tiny_figure_reads_in_three_significant_figures.py): the bad
     pattern on purpose. Never built or mounted. -->
<script setup lang="ts">
import { shown } from '@/lib/units'

const n = (v: number, d: number) => shown(v, d, 'en')
</script>
