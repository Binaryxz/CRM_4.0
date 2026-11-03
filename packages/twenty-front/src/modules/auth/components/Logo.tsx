import { styled } from '@linaria/react';
import { isNonEmptyString } from '@sniptt/guards';
import { AppPath } from 'twenty-shared/types';
import { getImageAbsoluteURI, isDefined } from 'twenty-shared/utils';
import { UndecoratedLink } from 'twenty-ui/navigation';
import { themeCssVariables } from 'twenty-ui/theme-constants';
import { REACT_APP_SERVER_BASE_URL } from '~/config';
import { useRedirectToDefaultDomain } from '~/modules/domain-manager/hooks/useRedirectToDefaultDomain';

type LogoProps = {
  primaryLogo?: string | null;
  secondaryLogo?: string | null;
  placeholder?: string | null;
  onClick?: () => void;
};

const StyledContainer = styled.div`
  height: ${themeCssVariables.spacing[12]};
  margin-bottom: ${themeCssVariables.spacing[4]};
  margin-top: ${themeCssVariables.spacing[4]};

  position: relative;
  width: ${themeCssVariables.spacing[12]};
`;

const StyledPrimaryLogo = styled.div`
  background-position: center;
  background-repeat: no-repeat;
  background-size: contain;
  height: 100%;
  width: 100%;
`;

// Vendas Soberana shows a single, undistorted logo: the workspace logo when there
// is one, otherwise the app icon (upstream overlays a second logo as a badge).
export const Logo = ({ primaryLogo, secondaryLogo, onClick }: LogoProps) => {
  const { redirectToDefaultDomain } = useRedirectToDefaultDomain();
  const defaultPrimaryLogoUrl = `${window.location.origin}/images/icons/android/android-launchericon-192-192.png`;

  const logoUrl = getImageAbsoluteURI({
    imageUrl: isNonEmptyString(secondaryLogo)
      ? secondaryLogo
      : (primaryLogo ?? defaultPrimaryLogoUrl),
    baseUrl: REACT_APP_SERVER_BASE_URL,
  });

  const isUsingDefaultLogo =
    !isDefined(primaryLogo) && !isNonEmptyString(secondaryLogo);

  return (
    <StyledContainer onClick={() => onClick?.()}>
      {isUsingDefaultLogo ? (
        <UndecoratedLink
          to={AppPath.SignInUp}
          onClick={redirectToDefaultDomain}
        >
          <StyledPrimaryLogo style={{ backgroundImage: `url(${logoUrl})` }} />
        </UndecoratedLink>
      ) : (
        <StyledPrimaryLogo style={{ backgroundImage: `url(${logoUrl})` }} />
      )}
    </StyledContainer>
  );
};
