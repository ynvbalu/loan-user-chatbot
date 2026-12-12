package com.loan.service.impl;

import com.loan.dto.LoanDTO;
import com.loan.dto.LoanTransferDTO;
import com.loan.entity.Loan;
import com.loan.entity.User;
import com.loan.exception.LoanConflictException;
import java.util.LinkedHashSet;
import com.loan.repository.LoanRepository;
import com.loan.repository.UserRepository;
import com.loan.service.LoanService;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.stream.Collectors;

@Service
public class LoanServiceImpl implements LoanService {

    @Autowired
    private LoanRepository loanRepository;

    @Autowired
    private UserRepository userRepository;

    @Override
    @Transactional
    public LoanDTO createLoan(LoanDTO loanDTO) {
        User user = userRepository.findById(loanDTO.getUserId())
                .orElseThrow(() -> new EntityNotFoundException("User not found with id: " + loanDTO.getUserId()));
        
        Loan loan = new Loan();
        applyLoanFields(loan, loanDTO);
        loan.setUser(user);
        
        Loan savedLoan = loanRepository.save(loan);
        return convertToDTO(savedLoan);
    }

    @Override
    public List<LoanDTO> getAllLoans() {
        return loanRepository.findAll().stream()
                .map(this::convertToDTO)
                .collect(Collectors.toList());
    }

    @Override
    public LoanDTO getLoanById(Long id) {
        return loanRepository.findById(id)
                .map(this::convertToDTO)
                .orElseThrow(() -> new EntityNotFoundException("Loan not found with id: " + id));
    }

    @Override
    public List<LoanDTO> getLoansByUserId(Long userId) {
        return loanRepository.findByUserId(userId).stream()
                .map(this::convertToDTO)
                .collect(Collectors.toList());
    }

    @Override
    @Transactional(readOnly = true)
    public List<LoanDTO> getLoansByUsername(String username) {
        return loanRepository.findByUserUsernameIgnoreCase(username)
                .stream()
                .map(this::convertToDTO)
                .collect(Collectors.toList());
    }

    @Override
    @Transactional
    public LoanDTO updateLoan(Long id, LoanDTO loanDTO) {
        Loan loan = loanRepository.findById(id)
                .orElseThrow(() -> new EntityNotFoundException("Loan not found with id: " + id));
        
        applyLoanFields(loan, loanDTO);
        
        Loan updatedLoan = loanRepository.save(loan);
        return convertToDTO(updatedLoan);
    }

    @Override
    @Transactional
    public void deleteLoan(Long id) {
        if (!loanRepository.existsById(id)) {
            throw new EntityNotFoundException("Loan not found with id: " + id);
        }
        loanRepository.deleteById(id);
    }

    @Override
    public Long countLoans() {
        return loanRepository.count();
    }

    @Override
    public boolean existsById(Long id) {
        return loanRepository.existsById(id);
    }

    @Override
    @Transactional
    public void transferLoans(LoanTransferDTO transferDTO) {
        User fromUser = userRepository.findByUsernameIgnoreCase(transferDTO.getFromUsername())
                .orElseThrow(() -> new EntityNotFoundException("Source user not found with username: " + transferDTO.getFromUsername()));
        
        User toUser = userRepository.findByUsernameIgnoreCase(transferDTO.getToUsername())
                .orElseThrow(() -> new EntityNotFoundException("Target user not found with username: " + transferDTO.getToUsername()));
        
        if (transferDTO.isRequireSourceOoo() && !fromUser.isOooStatus()) {
            throw new LoanConflictException("Source user is not out of office");
        }

        List<Loan> loansToTransfer;
        if (transferDTO.getLoanIds() != null && !transferDTO.getLoanIds().isEmpty()) {
            var requested = new LinkedHashSet<>(transferDTO.getLoanIds());
            loansToTransfer = loanRepository.findAllById(requested);
            loansToTransfer.forEach(loan -> requested.remove(loan.getId()));
            if (!requested.isEmpty()) {
                throw new EntityNotFoundException("Loan IDs not found: " + requested);
            }
            
            // Verify all loans belong to the source user
            loansToTransfer.forEach(loan -> {
                if (!loan.getUser().getId().equals(fromUser.getId())) {
                    throw new LoanConflictException("Loan with ID " + loan.getId() + " does not belong to user: " + transferDTO.getFromUsername());
                }
            });
        } else {
            // Transfer all loans
            loansToTransfer = loanRepository.findByUserId(fromUser.getId());
            if (loansToTransfer.isEmpty()) {
                throw new LoanConflictException("No loans found for user: " + transferDTO.getFromUsername());
            }
        }
        
        loansToTransfer.forEach(loan -> loan.setUser(toUser));
        loanRepository.saveAll(loansToTransfer);
    }

    @Override
    @Transactional(readOnly = true)
    public boolean hasLoans(String username) {
        return loanRepository.existsByUserUsernameIgnoreCase(username);
    }

    private void applyLoanFields(Loan loan, LoanDTO loanDTO) {
        if (!loanDTO.getLoanNumber().equals(loan.getLoanNumber())
                && loanRepository.existsByLoanNumber(loanDTO.getLoanNumber())) {
            throw new LoanConflictException("Loan number already exists: " + loanDTO.getLoanNumber());
        }
        loan.setLoanNumber(loanDTO.getLoanNumber());
        loan.setStartDate(loanDTO.getStartDate());
        loan.setAmount(loanDTO.getAmount());
        loan.setInterestRate(loanDTO.getInterestRate());
        loan.setTerm(loanDTO.getTerm());
        loan.setStatus(loanDTO.getStatus());
    }

    private LoanDTO convertToDTO(Loan loan) {
        LoanDTO dto = new LoanDTO();
        dto.setId(loan.getId());
        dto.setLoanNumber(loan.getLoanNumber());
        dto.setAmount(loan.getAmount());
        dto.setInterestRate(loan.getInterestRate());
        dto.setTerm(loan.getTerm());
        dto.setStartDate(loan.getStartDate());
        dto.setStatus(loan.getStatus());
        dto.setUserId(loan.getUser().getId());
        dto.setUsername(loan.getUser().getUsername());
        dto.setEmail(loan.getUser().getEmail());
        return dto;
    }
} 