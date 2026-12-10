import { useEffect, useRef, useState } from 'react'

interface ResourceState<T> {
  key: string
  version: number
  data: T | null
  loading: boolean
  error: string | null
}

export function useResource<T>(
  key: string,
  loader: () => Promise<T>,
): {
  data: T | null
  loading: boolean
  error: string | null
  reload: () => void
} {
  const loaderRef = useRef(loader)
  const [state, setState] = useState<ResourceState<T>>({
    key: '',
    version: -1,
    data: null,
    loading: true,
    error: null,
  })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    loaderRef.current = loader
  }, [loader])

  useEffect(() => {
    let active = true
    loaderRef.current()
      .then((result) => {
        if (active) setState({ key, version, data: result, loading: false, error: null })
      })
      .catch((reason: unknown) => {
        if (active) setState({
          key,
          version,
          data: null,
          loading: false,
          error: reason instanceof Error ? reason.message : 'Unable to load this information.',
        })
      })
    return () => { active = false }
  }, [key, version])

  const current = state.key === key && state.version === version
  return {
    data: current ? state.data : null,
    loading: !current || state.loading,
    error: current ? state.error : null,
    reload: () => setVersion((currentVersion) => currentVersion + 1),
  }
}
