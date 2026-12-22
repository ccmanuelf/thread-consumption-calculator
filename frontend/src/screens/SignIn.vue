<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppLogo from '@/components/shared/AppLogo.vue'
import Field from '@/components/shared/Field.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, ApiError } from '@/api'

defineProps<{ needsAdmin: boolean }>()
const emit = defineEmits<{ signedIn: [] }>()

const { t } = useI18n()
const username = ref('')
const password = ref('')
const problem = ref('')

async function signIn() {
  problem.value = ''
  try {
    await api.signIn(username.value.trim(), password.value)
    password.value = ''
    emit('signedIn')
  }
  catch (error) {
    problem.value = error instanceof ApiError
      ? (error.status === 429 ? t('signIn.tooMany') : error.status === 401 ? t('signIn.failed') : error.problems.join(' '))
      : String(error)
  }
}
</script>

<template>
  <form class="mx-auto flex w-full max-w-80 flex-col gap-3 rounded-md border border-border bg-card p-4" @submit.prevent="signIn">
    <div class="flex items-center gap-3">
      <AppLogo :size="40" />
      <h2 class="text-heading-2">
        {{ t('signIn.title') }}
      </h2>
    </div>
    <p v-if="needsAdmin" class="text-muted-foreground">
      {{ t('signIn.needsAdmin') }}
    </p>
    <Field v-slot="{ id }" :label="t('signIn.username')">
      <Input :id="id" v-model="username" autocomplete="username" />
    </Field>
    <Field v-slot="{ id }" :label="t('signIn.password')">
      <Input :id="id" v-model="password" type="password" autocomplete="current-password" />
    </Field>
    <p v-if="problem" role="alert" class="text-destructive">
      {{ problem }}
    </p>
    <Button variant="primary" type="submit">
      {{ t('signIn.submit') }}
    </Button>
  </form>
</template>
