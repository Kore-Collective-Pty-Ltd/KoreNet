const { expect } = require("chai");
const { ethers } = require("hardhat");

const USD6 = (value) => ethers.parseUnits(value.toString(), 6);

describe("PrivateKoreLiquidityPair", function () {
  let admin;
  let trader;
  let outsider;
  let delegatedAdmin;
  let usdc;
  let koreStable;
  let factory;
  let pair;

  const CONTROLLER_ROLE = ethers.keccak256(
    ethers.toUtf8Bytes("CONTROLLER_ROLE")
  );

  beforeEach(async () => {
    [admin, trader, outsider, delegatedAdmin] = await ethers.getSigners();

    const MockERC20 = await ethers.getContractFactory("MockERC20");
    usdc = await MockERC20.deploy("USD Coin", "USDC", 6);

    const KoreStableV2 = await ethers.getContractFactory("KoreStableV2");
    koreStable = await KoreStableV2.deploy(admin.address);
    await koreStable.grantRole(CONTROLLER_ROLE, admin.address);

    await usdc.mint(admin.address, USD6(1_000_000));
    await usdc.mint(trader.address, USD6(50_000));
    await usdc.mint(outsider.address, USD6(50_000));

    await koreStable.mint(admin.address, USD6(1_000_000), "seed-liquidity");

    const Factory = await ethers.getContractFactory("PrivateKoreLiquidityFactory");
    factory = await Factory.deploy(admin.address);
    await factory.waitForDeployment();

    await factory.createPair(
      "USDC_KORESTABLE_PRIVATE",
      "USDC/KUSDv2",
      admin.address,
      await usdc.getAddress(),
      await koreStable.getAddress(),
      30
    );

    const pairRecord = await factory.pairAt(0);
    pair = await ethers.getContractAt("PrivateKoreLiquidityPair", pairRecord.pair);

    await pair.setTraderAccess(trader.address, true);

    const usdcAddress = await usdc.getAddress();
    const token0 = await pair.token0();
    const token1 = await pair.token1();
    const amount0 = token0.toLowerCase() === usdcAddress.toLowerCase()
      ? USD6(500_000)
      : USD6(500_000);
    const amount1 = token1.toLowerCase() === usdcAddress.toLowerCase()
      ? USD6(500_000)
      : USD6(500_000);

    await usdc.approve(await pair.getAddress(), USD6(500_000));
    await koreStable.approve(await pair.getAddress(), USD6(500_000));
    await pair.addLiquidity(amount0, amount1);
  });

  it("allows a whitelisted trader to swap into KoreStable", async () => {
    const amountIn = USD6(1_000);
    const quotedOut = await pair.quote(await usdc.getAddress(), amountIn);

    await usdc.connect(trader).approve(await pair.getAddress(), amountIn);

    const before = await koreStable.balanceOf(trader.address);
    await pair
      .connect(trader)
      .swapExactInput(await usdc.getAddress(), amountIn, quotedOut, trader.address);
    const after = await koreStable.balanceOf(trader.address);

    expect(after - before).to.equal(quotedOut);
  });

  it("rejects swaps from non-whitelisted traders", async () => {
    const amountIn = USD6(1_000);
    await usdc.connect(outsider).approve(await pair.getAddress(), amountIn);

    await expect(
      pair
        .connect(outsider)
        .swapExactInput(await usdc.getAddress(), amountIn, 0, outsider.address)
    ).to.be.reverted;
  });

  it("lets the deployer bootstrap trader and liquidity roles for a delegated admin pair", async () => {
    const Factory = await ethers.getContractFactory("PrivateKoreLiquidityFactory");
    const delegatedFactory = await Factory.deploy(admin.address);
    await delegatedFactory.waitForDeployment();

    await delegatedFactory.createPair(
      "USDC_KORESTABLE_PRIVATE_DELEGATED",
      "USDC/KUSDv2-DEL",
      delegatedAdmin.address,
      await usdc.getAddress(),
      await koreStable.getAddress(),
      30
    );

    const delegatedPairRecord = await delegatedFactory.pairAt(0);
    const delegatedPair = await ethers.getContractAt(
      "PrivateKoreLiquidityPair",
      delegatedPairRecord.pair
    );

    const liquidityAdminRole = await delegatedPair.LIQUIDITY_ADMIN_ROLE();

    await expect(
      delegatedPair.grantRole(liquidityAdminRole, trader.address)
    ).not.to.be.reverted;
    await expect(
      delegatedPair.setTraderAccess(trader.address, true)
    ).not.to.be.reverted;

    expect(
      await delegatedPair.hasRole(liquidityAdminRole, trader.address)
    ).to.equal(true);
    expect(
      await delegatedPair.hasRole(await delegatedPair.TRADER_ROLE(), trader.address)
    ).to.equal(true);
  });
});