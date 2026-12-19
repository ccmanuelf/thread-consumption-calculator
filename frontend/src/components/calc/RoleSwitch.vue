<script setup lang="ts">
import type { Role } from '@/composables/useRole'
import { IconUser, IconUserCog } from '@tabler/icons-vue'
import { useI18n } from 'vue-i18n'

// Shows the same screen as two roles, for a sample or a demo. A real app takes the role from the account (team
// mode) or runs as Admin (solo mode); it does not offer this switch. The pressed role is ink on the band (rule 1).
defineProps<{ roles: Role[] }>()
const model = defineModel<Role>({ required: true })
const { t } = useI18n()
</script>

<template>
  <div class="seg" role="group" :aria-label="t('calc.role.group')" data-testid="role-switch">
    <button
      v-for="role in roles"
      :key="role"
      type="button"
      :aria-pressed="model === role"
      :aria-label="t(`calc.role.${role}`)"
      @click="model = role"
    >
      <IconUserCog v-if="role === 'poweruser' || role === 'admin'" class="ic" aria-hidden="true" />
      <IconUser v-else class="ic" aria-hidden="true" />
      <span class="long">{{ t(`calc.role.${role}`) }}</span><span class="short" aria-hidden="true">{{ t(`calc.role.short.${role}`) }}</span>
    </button>
  </div>
</template>

<style scoped>
.short { display: none; }
@container (max-width: 700px) { .long, .ic { display: none; } .short { display: inline; } }
</style>
