const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("KoreCosignatoryMultisig (2-of-3)", function () {
    let multisig;
    let alice, bob, carol, outsider;
    let multisigAddress;

    beforeEach(async function () {
        [alice, bob, carol, outsider] = await ethers.getSigners();
        const Multisig = await ethers.getContractFactory("KoreCosignatoryMultisig");
        multisig = await Multisig.deploy(
            [alice.address, bob.address, carol.address], 2
        );
        await multisig.waitForDeployment();
        multisigAddress = await multisig.getAddress();
    });

    it("Should store the three owners and a threshold of two", async function () {
        expect(await multisig.required()).to.equal(2n);
        const owners = await multisig.getOwners();
        expect(owners).to.have.lengthOf(3);
        expect(owners).to.include(alice.address);
        expect(owners).to.include(bob.address);
        expect(owners).to.include(carol.address);
    });

    it("Should reject duplicate owners and invalid thresholds", async function () {
        const Multisig = await ethers.getContractFactory("KoreCosignatoryMultisig");
        await expect(
            Multisig.deploy([alice.address, alice.address], 1)
        ).to.be.revertedWith("Multisig: duplicate owner");
        await expect(
            Multisig.deploy([alice.address, bob.address], 3)
        ).to.be.revertedWith("Multisig: invalid required count");
        await expect(
            Multisig.deploy([ethers.ZeroAddress], 1)
        ).to.be.revertedWith("Multisig: zero owner");
    });

    it("Should not execute until the second confirmation", async function () {
        await alice.sendTransaction({ to: multisigAddress, value: ethers.parseEther("1") });
        await multisig.connect(alice).submitTransaction(outsider.address, ethers.parseEther("0.5"), "0x");

        const tx = await multisig.transactions(0);
        expect(tx.executed).to.equal(false);
        expect(await multisig.getConfirmationCount(0)).to.equal(1n);

        const before = await ethers.provider.getBalance(outsider.address);
        await multisig.connect(bob).confirmTransaction(0);
        const after = await ethers.provider.getBalance(outsider.address);
        expect(after - before).to.equal(ethers.parseEther("0.5"));
        expect((await multisig.transactions(0)).executed).to.equal(true);
    });

    it("Should reject non-owners, duplicate confirms and re-execution", async function () {
        await alice.sendTransaction({ to: multisigAddress, value: ethers.parseEther("1") });
        await multisig.connect(alice).submitTransaction(outsider.address, ethers.parseEther("0.5"), "0x");

        await expect(multisig.connect(outsider).confirmTransaction(0))
            .to.be.revertedWith("Multisig: not an owner");
        await expect(multisig.connect(alice).confirmTransaction(0))
            .to.be.revertedWith("Multisig: tx already confirmed");
        await expect(multisig.connect(outsider).submitTransaction(outsider.address, 0, "0x"))
            .to.be.revertedWith("Multisig: not an owner");

        await multisig.connect(bob).confirmTransaction(0);
        await expect(multisig.connect(carol).executeTransaction(0))
            .to.be.revertedWith("Multisig: tx already executed");
    });

    it("Should allow revoking a confirmation before execution", async function () {
        await multisig.connect(alice).submitTransaction(outsider.address, 0, "0x");
        await multisig.connect(alice).revokeConfirmation(0);
        expect(await multisig.getConfirmationCount(0)).to.equal(0n);
        await multisig.connect(alice).confirmTransaction(0);
        expect(await multisig.getConfirmationCount(0)).to.equal(1n);
    });

    it("Should clamp getTransactionIds to the filtered result count", async function () {
        await alice.sendTransaction({ to: multisigAddress, value: ethers.parseEther("1") });
        await multisig.connect(alice).submitTransaction(outsider.address, 1, "0x");
        await multisig.connect(bob).confirmTransaction(0);
        await multisig.connect(alice).submitTransaction(outsider.address, 2, "0x");

        // Range beyond the filtered count must not return phantom ids.
        expect(await multisig.getTransactionIds(0, 100, true, false))
            .to.deep.equal([1n]);
        expect(await multisig.getTransactionIds(0, 100, false, true))
            .to.deep.equal([0n]);
        expect(await multisig.getTransactionIds(50, 100, false, true))
            .to.deep.equal([]);
    });
});
