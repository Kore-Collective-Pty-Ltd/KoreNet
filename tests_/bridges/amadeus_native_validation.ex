defmodule KoreNet.NativeCheckpointValidation do
  def wait_ready(deadline) do
    cond do
      :persistent_term.get(NodeInited, false) == true and DB.Chain.height() > 0 ->
        validate()

      System.monotonic_time(:millisecond) >= deadline ->
        IO.puts("KORENET_NATIVE_VALIDATION_TIMEOUT")
        System.halt(2)

      true ->
        Process.send_after(self(), :check_ready, 100)
        receive do
          :check_ready -> wait_ready(deadline)
        end
    end
  end

  def validate do
    true = Application.fetch_env!(:ama, :testnet)
    false = Application.fetch_env!(:ama, :autoupdate)
    bytecode = File.read!("/input/checkpoint.wasm")
    result = API.Contract.validate(bytecode)
    case result do
      %{error: status} when status in [:ok, "ok"] ->
        digest = :crypto.hash(:sha256, bytecode) |> Base.encode16(case: :lower)
        IO.puts("KORENET_NATIVE_VALIDATION_PASS sha256=" <> digest)
        if System.get_env("KORENET_LOCAL_DEPLOY_TEST") == "true", do: deployment_test(digest)
        System.halt(0)

      _ ->
        IO.puts("KORENET_NATIVE_VALIDATION_FAIL")
        IO.inspect(result, limit: 20, printable_limit: 2000)
        System.halt(1)
    end
  end

  def deployment_test(digest) do
    ["lo"] = File.ls!("/sys/class/net")
    [owner, other | _] = Application.fetch_env!(:ama, :keys)
    genesis = "0x" <> String.duplicate("a", 64)
    record = Enum.join([
      "7777", genesis, "100", "0x" <> String.duplicate("b", 64),
      "0x" <> String.duplicate("c", 64), "0x" <> String.duplicate("d", 64),
      "b1860556-6b76-496f-9a62-fc9c51077af6", "333eaaed-c1be-4613-9f27-b68e40775288"
    ], "|")
    expect_receipt(Testnet.deploy(owner, "/input/checkpoint.wasm"), true, "deploy")
    expect_receipt(Testnet.call(owner.seed, owner.pk, "configure", ["7777", genesis]), true, "configure")
    expect_receipt(Testnet.call(owner.seed, owner.pk, "submit", [record]), true, "submit")
    ^record = API.Contract.get("account:" <> owner.pk <> ":storage:latest")
    expect_receipt(Testnet.call(owner.seed, owner.pk, "submit", [record]), true, "replay")
    expect_receipt(Testnet.call(other.seed, owner.pk, "submit", [record]), false, "unauthorized", "unauthorized")
    conflict = String.replace(record, "0x" <> String.duplicate("b", 64), "0x" <> String.duplicate("e", 64))
    expect_receipt(Testnet.call(owner.seed, owner.pk, "submit", [conflict]), false, "conflict", "checkpoint_conflict")
    ^record = API.Contract.get("account:" <> owner.pk <> ":storage:latest")
    IO.puts("KORENET_LOCAL_DEPLOYMENT_PASS sha256=" <> digest)
  end

  def expect_receipt(result, expected_success, step, rejection_reason \\ nil) do
    case result do
      %{error: :ok, receipt: %{success: ^expected_success}} ->
        if rejection_reason do
          receipt = result.receipt
          true = String.contains?(Enum.join([receipt.result | receipt.logs], "\n"), rejection_reason)
        end
        IO.puts("KORENET_LOCAL_STEP_PASS " <> step)
      _ ->
        IO.puts("KORENET_LOCAL_STEP_FAIL " <> step)
        IO.inspect(Map.take(Map.get(result, :receipt, %{}), [:success, :result, :logs]),
          limit: 10, printable_limit: 1500)
        System.halt(1)
    end
  end
end

spawn(fn ->
  try do
    KoreNet.NativeCheckpointValidation.wait_ready(System.monotonic_time(:millisecond) + 45_000)
  rescue
    _ ->
      IO.puts("KORENET_NATIVE_TEST_EXCEPTION")
      System.halt(1)
  catch
    _, _ ->
      IO.puts("KORENET_NATIVE_TEST_THROW")
      System.halt(1)
  end
end)