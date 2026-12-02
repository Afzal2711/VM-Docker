// True once every TanStack query in the list has data to render.
export const isReady = queries => queries.every(q => q.data !== undefined)
