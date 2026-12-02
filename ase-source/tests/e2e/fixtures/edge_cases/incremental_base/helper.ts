export class CounterClient {
  buildIncrement(delta: bigint) {
    return { fn: "increment", args: [delta] };
  }
}
