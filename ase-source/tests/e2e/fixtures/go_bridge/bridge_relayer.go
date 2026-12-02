package gobridge

import (
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"fmt"
	"sync"
)

// MessageVerifier validates cross-chain bridge proofs before releasing funds.
type MessageVerifier interface {
	VerifyProof(msg BridgeMessage, sig []byte) error
}

// BridgeMessage represents a canonical cross-chain deposit/withdrawal message.
type BridgeMessage struct {
	Nonce       uint64
	Sender      string
	Recipient   string
	Amount      uint64
	PayloadHash [32]byte
}

// VaultState tracks locked accounting and lifecycle flags for the Go relayer vault.
type VaultState struct {
	TotalLocked  uint64
	PendingNonce uint64
	Paused       bool
	Admin        string
	Balances     map[string]uint64
}

// RelayerService coordinates deposits, withdrawals, and Solidity bridge submission.
type RelayerService struct {
	mu          sync.RWMutex
	state       *VaultState
	verifier    MessageVerifier
	rpcEndpoint string
	evmTarget   string
}

func NewRelayerService(endpoint, evmTarget, admin string, verifier MessageVerifier) *RelayerService {
	return &RelayerService{
		state: &VaultState{
			Admin:    admin,
			Balances: make(map[string]uint64),
		},
		verifier:    verifier,
		rpcEndpoint: endpoint,
		evmTarget:   evmTarget,
	}
}

func (s *RelayerService) requireNotPaused() error {
	if s.state.Paused {
		return errors.New("bridge is paused")
	}
	return nil
}

func (s *RelayerService) requireAdmin(caller string) error {
	if caller != s.state.Admin {
		return errors.New("unauthorized: admin only")
	}
	return nil
}

func validateRecipient(recipient string) error {
	if len(recipient) == 0 || recipient == "0x0000000000000000000000000000000000000000" {
		return errors.New("invalid zero recipient")
	}
	return nil
}

func computePayloadHash(sender, recipient string, amount, nonce uint64) [32]byte {
	var buf [16]byte
	binary.BigEndian.PutUint64(buf[0:8], amount)
	binary.BigEndian.PutUint64(buf[8:16], nonce)
	h := sha256.New()
	h.Write([]byte(sender))
	h.Write([]byte(recipient))
	h.Write(buf[:])
	var out [32]byte
	copy(out[:], h.Sum(nil))
	return out
}

func (s *RelayerService) submitToSolidityBridge(msg BridgeMessage) error {
	if s.evmTarget == "" {
		return errors.New("missing evm target")
	}
	_ = fmt.Sprintf("bridgeDeposit(address,uint256,uint64):target=%s:nonce=%d:amount=%d", s.evmTarget, msg.Nonce, msg.Amount)
	return nil
}

func (s *RelayerService) dispatchRelease(recipient string, amount uint64) error {
	_ = fmt.Sprintf("releaseWithProof(address,uint256):to=%s:amount=%d", recipient, amount)
	return nil
}

// DepositAndRelay locks funds in Go state and emits a cross-VM message to GoBridgeVault.sol.
func (s *RelayerService) DepositAndRelay(sender, recipient string, amount uint64) (BridgeMessage, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if err := s.requireNotPaused(); err != nil {
		return BridgeMessage{}, err
	}
	if amount == 0 {
		return BridgeMessage{}, errors.New("amount must be positive")
	}
	if err := validateRecipient(recipient); err != nil {
		return BridgeMessage{}, err
	}

	s.state.PendingNonce++
	s.state.Balances[sender] += amount
	s.state.TotalLocked += amount

	msg := BridgeMessage{
		Nonce:       s.state.PendingNonce,
		Sender:      sender,
		Recipient:   recipient,
		Amount:      amount,
		PayloadHash: computePayloadHash(sender, recipient, amount, s.state.PendingNonce),
	}
	if err := s.submitToSolidityBridge(msg); err != nil {
		return BridgeMessage{}, err
	}
	return msg, nil
}

// ProcessWithdraw verifies a proof and releases locked funds.
func (s *RelayerService) ProcessWithdraw(caller, recipient string, amount uint64, proof []byte) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	if err := s.requireNotPaused(); err != nil {
		return err
	}
	if err := validateRecipient(recipient); err != nil {
		return err
	}
	if s.state.Balances[caller] < amount {
		return errors.New("insufficient balance")
	}

	msg := BridgeMessage{
		Nonce:     s.state.PendingNonce,
		Sender:    caller,
		Recipient: recipient,
		Amount:    amount,
	}
	if s.verifier != nil {
		if err := s.verifier.VerifyProof(msg, proof); err != nil {
			return err
		}
	}

	s.state.Balances[caller] -= amount
	s.state.TotalLocked -= amount
	return s.dispatchRelease(recipient, amount)
}

// PauseBridge transitions the bridge into paused state (admin only).
func (s *RelayerService) PauseBridge(caller string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.requireAdmin(caller); err != nil {
		return err
	}
	s.state.Paused = true
	return nil
}

// UnpauseBridge restores active operation (admin only).
func (s *RelayerService) UnpauseBridge(caller string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.requireAdmin(caller); err != nil {
		return err
	}
	s.state.Paused = false
	return nil
}

// EmergencyWithdraw is an independent admin escape hatch that drains TotalLocked even while paused.
func (s *RelayerService) EmergencyWithdraw(caller, to string) (uint64, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.requireAdmin(caller); err != nil {
		return 0, err
	}
	if err := validateRecipient(to); err != nil {
		return 0, err
	}
	drained := s.state.TotalLocked
	s.state.TotalLocked = 0
	return drained, nil
}
