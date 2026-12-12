package com.loan.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import lombok.Data;
import java.util.List;

@Data
public class LoanTransferDTO {
    @NotBlank(message = "From username is required")
    private String fromUsername;

    @NotBlank(message = "To username is required")
    private String toUsername;
    
    private boolean requireSourceOoo;

    private List<@NotNull @Positive Long> loanIds; // Optional list of loan IDs to transfer. If null, transfer all loans
} 